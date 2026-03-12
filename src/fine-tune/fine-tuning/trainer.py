from .metrics import compute_metrics
from .load_model import MultiTaskBertClass
from transformers import AutoTokenizer, BertConfig, BertModel, BertPreTrainedModel
from transformers import Trainer, TrainerCallback, TrainingArguments, EarlyStoppingCallback
from .load_and_prepare_data import DataClass
from sklearn.utils.class_weight import compute_class_weight
import numpy as np
import torch
import mlflow
import mlflow.pytorch
from datetime import datetime
import os
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
from sklearn.metrics import confusion_matrix, ConfusionMatrixDisplay


MLFLOW_TRACKING_URI = "./mlruns"
EXPERIMENT_NAME = "multi_task_bert_calcam"

RESULTS_DIRECTORY = './results/experiment'
PRETRAINED_MODEL_NAME = "bert-base-uncased"
BERT_CONFIG = BertConfig.from_pretrained(PRETRAINED_MODEL_NAME)
NUM_TRAIN_EPOCHS = 10

output_directory = RESULTS_DIRECTORY
eval_strategy = 'epoch'
per_device_train_batch_size = 16
per_device_eval_batch_size = 4
gradient_accumulation_steps = 2
learning_rate = 2e-5
weight_decay = 0.01
max_grad_norm = 1
num_train_epochs = NUM_TRAIN_EPOCHS
lr_scheduler_type = 'linear'
warmup_ratio = 0.05
logging_strategy = 'epoch'
save_strategy = 'epoch'
save_total_limit = 1
label_names = ['cc_opening', 'cc_closing_next_steps', 'cc_agenda_set', 'cc_patient_narrative_supported', 'cc_structure_signposting', 'cc_summary_checkback']
load_best_model_at_end = True
metric_for_best_model = 'eval_f1_mean'
greater_is_better = True
label_smoothing_factor = 0
report_to = 'none'
gradient_checkpointing = False

early_stop_callback = EarlyStoppingCallback(3)

print(learning_rate)

mlflow.set_tracking_uri(MLFLOW_TRACKING_URI)
mlflow.set_experiment(EXPERIMENT_NAME)

mlflow.start_run(run_name=f"training_{learning_rate}_avg_loss_batch:{per_device_train_batch_size}")

mlflow.log_params({
    'pretrained_model': PRETRAINED_MODEL_NAME,
    'output_directory': output_directory,
    'eval_strategy': eval_strategy,
    'per_device_train_batch_size': per_device_train_batch_size,
    'per_device_eval_batch_size': per_device_eval_batch_size,
    'gradient_accumulation_steps': gradient_accumulation_steps,
    'effective_batch_size': per_device_train_batch_size * gradient_accumulation_steps,
    'learning_rate': learning_rate,
    'weight_decay': weight_decay,
    'max_grad_norm': max_grad_norm,
    'num_train_epochs': num_train_epochs,
    'lr_scheduler_type': lr_scheduler_type,
    'warmup_ratio': warmup_ratio,
    'label_smoothing_factor': label_smoothing_factor,
    'gradient_checkpointing': gradient_checkpointing,
    'metric_for_best_model': metric_for_best_model,
    'class_weights': 'balanced',
})

mlflow.set_tag("model_type", "MultiTaskBERT")
mlflow.set_tag("framework", "transformers")
mlflow.set_tag("tasks", ",".join(label_names))
mlflow.set_tag("num_tasks", len(label_names))


class MLflowLoggingCallback(TrainerCallback):

    def on_log(self, args, state, control, logs=None, **kwargs):
        if logs is not None:
            metrics_to_log = {}
            for key, value in logs.items():
                if isinstance(value, (int, float)):
                    metrics_to_log[key] = value

            if metrics_to_log:
                mlflow.log_metrics(metrics_to_log, step=state.global_step)

    def on_evaluate(self, args, state, control, metrics=None, **kwargs):
        if metrics is not None:
            eval_metrics = {}
            for key, value in metrics.items():
                if isinstance(value, (int, float)):
                    eval_metrics[key] = value

            if eval_metrics:
                mlflow.log_metrics(eval_metrics, step=state.global_step)


class MultiTaskDataCollator:
    def __init__(self, tokenizer):
        self.tokenizer = tokenizer

    def __call__(self, features):
        batch = {
            'input_ids': torch.tensor([f['input_ids'] for f in features], dtype=torch.long),
            'attention_mask': torch.tensor([f['attention_mask'] for f in features], dtype=torch.long),
            'calcam1_labels': torch.tensor([f['cc_opening'] for f in features], dtype=torch.long),
            'calcam2_labels': torch.tensor([f['cc_closing_next_steps'] for f in features], dtype=torch.long),
            'calcam3_labels': torch.tensor([f['cc_agenda_set'] for f in features], dtype=torch.long),
            'calcam4_labels': torch.tensor([f['cc_patient_narrative_supported'] for f in features], dtype=torch.long),
            'calcam5_labels': torch.tensor([f['cc_structure_signposting'] for f in features], dtype=torch.long),
            'calcam6_labels': torch.tensor([f['cc_summary_checkback'] for f in features], dtype=torch.long),
        }
        return batch


class MultiTaskTrainer(Trainer):
    def compute_loss(self, model, inputs, return_outputs=False, num_items_in_batch=None):
        labels = {
            'calcam1_labels': inputs.pop('calcam1_labels'),
            'calcam2_labels': inputs.pop('calcam2_labels'),
            'calcam3_labels': inputs.pop('calcam3_labels'),
            'calcam4_labels': inputs.pop('calcam4_labels'),
            'calcam5_labels': inputs.pop('calcam5_labels'),
            'calcam6_labels': inputs.pop('calcam6_labels'),
        }

        outputs = model(**inputs, **labels)
        loss = outputs[0]

        if return_outputs:
            return loss, outputs
        return loss

    def prediction_step(self, model, inputs, prediction_loss_only, ignore_keys=None):
        labels = {
            'calcam1_labels': inputs.pop('calcam1_labels'),
            'calcam2_labels': inputs.pop('calcam2_labels'),
            'calcam3_labels': inputs.pop('calcam3_labels'),
            'calcam4_labels': inputs.pop('calcam4_labels'),
            'calcam5_labels': inputs.pop('calcam5_labels'),
            'calcam6_labels': inputs.pop('calcam6_labels'),
        }

        with torch.no_grad():
            outputs = model(**inputs, **labels)
            loss = outputs[0]
            logits = outputs[1:]

        if prediction_loss_only:
            return (loss, None, None)

        labels_tuple = (
            labels['calcam1_labels'],
            labels['calcam2_labels'],
            labels['calcam3_labels'],
            labels['calcam4_labels'],
            labels['calcam5_labels'],
            labels['calcam6_labels']
        )

        return (loss, logits, labels_tuple)


tokenizer = AutoTokenizer.from_pretrained(PRETRAINED_MODEL_NAME)
data_collator = MultiTaskDataCollator(tokenizer)

# 1. Load and split data FIRST
data_class = DataClass(
    data_path='/workspace/intern-proj-abim/Intern-Project/src/label-data/calgary_data_files/merged_dataset_clean.csv',
    model_path=PRETRAINED_MODEL_NAME
)
train_data, val_data, test_data = data_class.split_data()

print(train_data.column_names)

mlflow.log_param("train_size", len(train_data))
mlflow.log_param("val_size", len(val_data))
mlflow.log_param("test_size", len(test_data))

# 2. Compute class weights from training data
train_df = train_data.to_pandas()
class_weights = []
for col in label_names:
    weights = compute_class_weight('balanced', classes=np.array([0, 1]), y=train_df[col])
    class_weights.append(torch.tensor(weights, dtype=torch.float))
    print(f"{col} class weights: {weights}")

# 3. Instantiate model with class weights
model = MultiTaskBertClass.from_pretrained(
    PRETRAINED_MODEL_NAME,
    config=BERT_CONFIG,
    class_weights=class_weights
)

total_params = sum(p.numel() for p in model.parameters())
trainable_params = sum(p.numel() for p in model.parameters() if p.requires_grad)
mlflow.log_param("total_parameters", total_params)
mlflow.log_param("trainable_parameters", trainable_params)

training_args = TrainingArguments(
    output_dir=output_directory,
    eval_strategy=eval_strategy,
    learning_rate=learning_rate,
    per_device_train_batch_size=per_device_train_batch_size,
    per_device_eval_batch_size=per_device_eval_batch_size,
    num_train_epochs=num_train_epochs,
    weight_decay=weight_decay,
    label_names=label_names,
    max_grad_norm=max_grad_norm,
    lr_scheduler_type=lr_scheduler_type,
    warmup_ratio=warmup_ratio,
    logging_strategy=logging_strategy,
    save_strategy=save_strategy,
    save_total_limit=save_total_limit,
    load_best_model_at_end=load_best_model_at_end,
    metric_for_best_model=metric_for_best_model,
    greater_is_better=greater_is_better,
    label_smoothing_factor=label_smoothing_factor,
    report_to=report_to,
    gradient_checkpointing=gradient_checkpointing,
    gradient_accumulation_steps=gradient_accumulation_steps
)

early_stop_callback = EarlyStoppingCallback(3)
mlflow_callback = MLflowLoggingCallback()

trainer = MultiTaskTrainer(
    model=model,
    args=training_args,
    train_dataset=train_data,
    eval_dataset=val_data,
    compute_metrics=compute_metrics,
    data_collator=data_collator,
    callbacks=[mlflow_callback]
)

# Calgary-Cambridge construct names mapped to each calcam task
CONSTRUCT_NAMES = [
    "Opening",
    "Closing &\nNext Steps",
    "Agenda\nSetting",
    "Patient Narrative\nSupported",
    "Structure &\nSignposting",
    "Summary &\nCheckback",
]
TASK_KEYS = ['calcam1_labels', 'calcam2_labels', 'calcam3_labels', 'calcam4_labels', 'calcam5_labels', 'calcam6_labels']

print("Starting training...")
try:
    train_result = trainer.train()

    mlflow.log_metrics({
        "final_train_loss": train_result.training_loss,
        "train_runtime": train_result.metrics['train_runtime'],
        "train_samples_per_second": train_result.metrics['train_samples_per_second'],
        "train_steps_per_second": train_result.metrics['train_steps_per_second']
    })

    print("Evaluating on test set...")
    test_metrics = trainer.evaluate(test_data)
    mlflow.log_metrics({f"test_{k}": v for k, v in test_metrics.items()})

    # -------------------------------------------------------------------------
    # Bar chart: per-task F1 + mean F1 on test set
    # -------------------------------------------------------------------------
    print("Generating F1 bar chart...")

    # Debug: print keys so you can verify the exact names if something looks off
    print("Test metric keys:", list(test_metrics.keys()))

    f1_keys = [
        'eval_f1_calcam1',
        'eval_f1_calcam2',
        'eval_f1_calcam3',
        'eval_f1_calcam4',
        'eval_f1_calcam5',
        'eval_f1_calcam6',
        'eval_f1_mean',
    ]
    bar_labels = CONSTRUCT_NAMES + ["Mean F1"]
    f1_values = [test_metrics.get(k, 0.0) for k in f1_keys]

    fig, ax = plt.subplots(figsize=(13, 6))
    colors = ['#4C72B0'] * 6 + ['#DD8452']  # per-task = blue, mean = orange
    bars = ax.bar(bar_labels, f1_values, color=colors, edgecolor='white', linewidth=0.8, width=0.6)

    # Value labels on top of each bar
    for bar, val in zip(bars, f1_values):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 0.012,
            f'{val:.3f}',
            ha='center', va='bottom', fontsize=10, fontweight='semibold'
        )

    # Dashed reference line at mean F1
    mean_f1 = f1_values[-1]
    ax.axhline(
        y=mean_f1, color='#DD8452', linestyle='--', linewidth=1.4,
        alpha=0.7, label=f'Mean F1 = {mean_f1:.3f}'
    )

    ax.set_ylim(0, 1.12)
    ax.set_ylabel('F1 Score', fontsize=12)
    ax.set_title('Test Set F1 — Calgary-Cambridge Constructs', fontsize=14, fontweight='bold')
    ax.legend(fontsize=10)
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)

    plt.tight_layout()
    bar_chart_path = os.path.join(output_directory, 'test_f1_bar_chart.png')
    plt.savefig(bar_chart_path, dpi=150, bbox_inches='tight')
    mlflow.log_artifact(bar_chart_path, artifact_path="plots")
    plt.show()
    print(f"F1 bar chart saved to {bar_chart_path} and logged to MLflow.")

    # -------------------------------------------------------------------------
    # Confusion matrices: one per task on test set
    # -------------------------------------------------------------------------
    print("Generating confusion matrices...")
    all_preds = [[] for _ in range(6)]
    all_labels_cm = [[] for _ in range(6)]

    for batch in trainer.get_test_dataloader(test_data):
        batch = {k: v.to(trainer.args.device) for k, v in batch.items()}
        task_labels = {k: batch.pop(k) for k in TASK_KEYS}

        with torch.no_grad():
            outputs = model(**batch, **task_labels)
        logits_tuple = outputs[1:]

        for i, logits in enumerate(logits_tuple):
            all_preds[i].extend(torch.argmax(logits, dim=-1).cpu().numpy().tolist())
            all_labels_cm[i].extend(task_labels[TASK_KEYS[i]].cpu().numpy().tolist())

    fig = plt.figure(figsize=(18, 12))
    fig.suptitle('Confusion Matrices — Test Set', fontsize=16, fontweight='bold')
    gs = gridspec.GridSpec(2, 3, figure=fig, hspace=0.45, wspace=0.35)

    for i, name in enumerate(CONSTRUCT_NAMES):
        ax = fig.add_subplot(gs[i // 3, i % 3])
        cm = confusion_matrix(all_labels_cm[i], all_preds[i], labels=[0, 1])
        ConfusionMatrixDisplay(cm, display_labels=['Neg', 'Pos']).plot(
            ax=ax, cmap=plt.cm.Blues, colorbar=False, values_format='d'
        )
        ax.set_title(name, fontsize=10, fontweight='semibold')

    plt.tight_layout()
    cm_path = os.path.join(output_directory, 'confusion_matrices.png')
    plt.savefig(cm_path, dpi=150, bbox_inches='tight')
    mlflow.log_artifact(cm_path, artifact_path="plots")
    plt.show()
    print(f"Confusion matrices saved to {cm_path} and logged to MLflow.")

    # -------------------------------------------------------------------------
    # Save model + tokenizer
    # -------------------------------------------------------------------------
    print("Saving model...")
    model_path = os.path.join(output_directory, "final_model")
    trainer.save_model(model_path)

    try:
        mlflow.pytorch.log_model(
            pytorch_model=model,
            artifact_path="model",
            registered_model_name="MultiTaskBERT_CalCam"
        )
    except Exception as e:
        print(f"Warning: Could not log model to MLflow registry: {e}")
        mlflow.log_artifacts(model_path, artifact_path="model")

    tokenizer_path = os.path.join(output_directory, "tokenizer")
    tokenizer.save_pretrained(tokenizer_path)
    mlflow.log_artifacts(tokenizer_path, artifact_path="tokenizer")

    print("Training complete!")
    print(f"MLflow run ID: {mlflow.active_run().info.run_id}")
    print(f"Test metrics: {test_metrics}")

except Exception as e:
    print(f"Error during training: {e}")
    mlflow.log_param("error", str(e))
    raise
finally:
    mlflow.end_run()