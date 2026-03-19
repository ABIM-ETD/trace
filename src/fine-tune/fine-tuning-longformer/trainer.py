from .metrics import compute_metrics
from .load_model import MultiTaskLongformerClass
from transformers import AutoTokenizer, LongformerConfig
from transformers import Trainer, TrainerCallback, TrainingArguments, EarlyStoppingCallback
from .load_and_prepare_data import DataClass
from sklearn.utils.class_weight import compute_class_weight
import numpy as np
import torch
import mlflow
import mlflow.pytorch
import os
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
from sklearn.metrics import confusion_matrix, ConfusionMatrixDisplay
import itertools

# ─────────────────────────────────────────────────────────────────────────────
# HYPERPARAMETER GRID — edit these lists to control what gets swept
# ─────────────────────────────────────────────────────────────────────────────
BATCH_SIZES    = [2,4,8]
LEARNING_RATES = [2e-5,1e-5,3e-5]
EPOCH_OPTIONS  = [20]

# ─────────────────────────────────────────────────────────────────────────────
# FIXED SETTINGS
# ─────────────────────────────────────────────────────────────────────────────
PRETRAINED_MODEL_NAME   = "yikuan8/Clinical-Longformer"
RESULTS_DIRECTORY       = './results/sweep'
MLFLOW_TRACKING_URI     = "./mlruns"
EXPERIMENT_NAME         = "longformer_sweep_calcam"
DATA_PATH               = '/workspace/intern-proj-abim/Intern-Project/src/label-data/calgary_data_files/merged_dataset_clean.csv'

weight_decay            = 0.01
max_grad_norm           = 1
lr_scheduler_type       = 'linear'
gradient_accumulation_steps = 8
label_names             = [
    'cc_opening', 'cc_closing_next_steps', 'cc_agenda_set',
    'cc_patient_narrative_supported', 'cc_structure_signposting', 'cc_summary_checkback'
]
CONSTRUCT_NAMES         = [
    "Opening", "Closing &\nNext Steps", "Agenda\nSetting",
    "Patient Narrative\nSupported", "Structure &\nSignposting", "Summary &\nCheckback",
]
TASK_KEYS               = [
    'calcam1_labels', 'calcam2_labels', 'calcam3_labels',
    'calcam4_labels', 'calcam5_labels', 'calcam6_labels'
]

os.makedirs(RESULTS_DIRECTORY, exist_ok=True)

mlflow.set_tracking_uri(MLFLOW_TRACKING_URI)
mlflow.set_experiment(EXPERIMENT_NAME)


# ─────────────────────────────────────────────────────────────────────────────
# CALLBACKS & COLLATOR
# ─────────────────────────────────────────────────────────────────────────────
class MLflowLoggingCallback(TrainerCallback):
    def on_log(self, args, state, control, logs=None, **kwargs):
        if logs:
            mlflow.log_metrics(
                {k: v for k, v in logs.items() if isinstance(v, (int, float))},
                step=state.global_step
            )

    def on_evaluate(self, args, state, control, metrics=None, **kwargs):
        if metrics:
            mlflow.log_metrics(
                {k: v for k, v in metrics.items() if isinstance(v, (int, float))},
                step=state.global_step
            )


class MultiTaskDataCollator:
    def __init__(self, tokenizer):
        self.tokenizer = tokenizer

    def __call__(self, features):
        input_ids = torch.tensor([f['input_ids'] for f in features], dtype=torch.long)
        global_attention_mask = torch.zeros_like(input_ids)
        global_attention_mask[:, 0] = 1

        return {
            'input_ids': input_ids,
            'attention_mask': torch.tensor([f['attention_mask'] for f in features], dtype=torch.long),
            'global_attention_mask': global_attention_mask,
            'calcam1_labels': torch.tensor([f['cc_opening'] for f in features], dtype=torch.long),
            'calcam2_labels': torch.tensor([f['cc_closing_next_steps'] for f in features], dtype=torch.long),
            'calcam3_labels': torch.tensor([f['cc_agenda_set'] for f in features], dtype=torch.long),
            'calcam4_labels': torch.tensor([f['cc_patient_narrative_supported'] for f in features], dtype=torch.long),
            'calcam5_labels': torch.tensor([f['cc_structure_signposting'] for f in features], dtype=torch.long),
            'calcam6_labels': torch.tensor([f['cc_summary_checkback'] for f in features], dtype=torch.long),
        }


class MultiTaskTrainer(Trainer):
    def compute_loss(self, model, inputs, return_outputs=False, num_items_in_batch=None):
        labels = {k: inputs.pop(k) for k in list(inputs.keys()) if k.startswith('calcam')}
        outputs = model(**inputs, **labels)
        loss = outputs[0]
        return (loss, outputs) if return_outputs else loss

    def prediction_step(self, model, inputs, prediction_loss_only, ignore_keys=None):
        labels = {k: inputs.pop(k) for k in list(inputs.keys()) if k.startswith('calcam')}
        with torch.no_grad():
            outputs = model(**inputs, **labels)
        loss, logits = outputs[0], outputs[1:]
        if prediction_loss_only:
            return (loss, None, None)
        labels_tuple = tuple(labels[k] for k in TASK_KEYS)
        return (loss, logits, labels_tuple)


# ─────────────────────────────────────────────────────────────────────────────
# LOAD DATA ONCE — reused across all runs
# ─────────────────────────────────────────────────────────────────────────────
print("Loading and splitting data...")
tokenizer    = AutoTokenizer.from_pretrained(PRETRAINED_MODEL_NAME)
data_collator = MultiTaskDataCollator(tokenizer)

data_class = DataClass(data_path=DATA_PATH, model_path=PRETRAINED_MODEL_NAME)
train_data, val_data, test_data = data_class.split_data()
print(f"Train: {len(train_data)} | Val: {len(val_data)} | Test: {len(test_data)}")

train_df = train_data.to_pandas()
class_weights = []
for col in label_names:
    weights = compute_class_weight('balanced', classes=np.array([0, 1]), y=train_df[col])
    class_weights.append(torch.tensor(weights, dtype=torch.float))
    print(f"{col} class weights: {weights}")


# ─────────────────────────────────────────────────────────────────────────────
# PLOTTING HELPERS
# ─────────────────────────────────────────────────────────────────────────────
def save_bar_chart(test_metrics, run_name, output_dir):
    f1_keys = [f'eval_f1_calcam{i}' for i in range(1, 7)] + ['eval_f1_mean']
    bar_labels = CONSTRUCT_NAMES + ["Mean F1"]
    f1_values  = [test_metrics.get(k, 0.0) for k in f1_keys]

    fig, ax = plt.subplots(figsize=(13, 6))
    colors = ['#4C72B0'] * 6 + ['#DD8452']
    bars = ax.bar(bar_labels, f1_values, color=colors, edgecolor='white', linewidth=0.8, width=0.6)

    for bar, val in zip(bars, f1_values):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.012,
                f'{val:.3f}', ha='center', va='bottom', fontsize=10, fontweight='semibold')

    mean_f1 = f1_values[-1]
    ax.axhline(y=mean_f1, color='#DD8452', linestyle='--', linewidth=1.4,
               alpha=0.7, label=f'Mean F1 = {mean_f1:.3f}')
    ax.set_ylim(0, 1.12)
    ax.set_ylabel('F1 Score', fontsize=12)
    ax.set_title(f'Test F1 — {run_name}', fontsize=13, fontweight='bold')
    ax.legend(fontsize=10)
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    plt.tight_layout()

    path = os.path.join(output_dir, f'bar_chart_{run_name}.png')
    plt.savefig(path, dpi=150, bbox_inches='tight')
    plt.close()
    return path


def save_confusion_matrices(model, trainer, test_data, run_name, output_dir):
    all_preds     = [[] for _ in range(6)]
    all_labels_cm = [[] for _ in range(6)]

    for batch in trainer.get_test_dataloader(test_data):
        batch       = {k: v.to(trainer.args.device) for k, v in batch.items()}
        task_labels = {k: batch.pop(k) for k in TASK_KEYS}
        with torch.no_grad():
            outputs = model(**batch, **task_labels)
        for i, logits in enumerate(outputs[1:]):
            all_preds[i].extend(torch.argmax(logits, dim=-1).cpu().numpy().tolist())
            all_labels_cm[i].extend(task_labels[TASK_KEYS[i]].cpu().numpy().tolist())

    fig = plt.figure(figsize=(18, 12))
    fig.suptitle(f'Confusion Matrices — {run_name}', fontsize=14, fontweight='bold')
    gs  = gridspec.GridSpec(2, 3, figure=fig, hspace=0.45, wspace=0.35)

    for i, name in enumerate(CONSTRUCT_NAMES):
        ax = fig.add_subplot(gs[i // 3, i % 3])
        cm = confusion_matrix(all_labels_cm[i], all_preds[i], labels=[0, 1])
        ConfusionMatrixDisplay(cm, display_labels=['Neg', 'Pos']).plot(
            ax=ax, cmap=plt.cm.Blues, colorbar=False, values_format='d')
        ax.set_title(name, fontsize=10, fontweight='semibold')

    plt.tight_layout()
    path = os.path.join(output_dir, f'confusion_{run_name}.png')
    plt.savefig(path, dpi=150, bbox_inches='tight')
    plt.close()
    return path


# ─────────────────────────────────────────────────────────────────────────────
# SWEEP LOOP
# ─────────────────────────────────────────────────────────────────────────────
all_results = []
combos      = list(itertools.product(BATCH_SIZES, LEARNING_RATES, EPOCH_OPTIONS))
print(f"\nStarting sweep — {len(combos)} combinations\n")

for batch_size, lr, epochs in combos:

    warmup_ratio = 0.10 if batch_size >= 8 else 0.05
    run_name   = f"bs{batch_size}_lr{lr:.0e}_ep{epochs}"
    output_dir = os.path.join(RESULTS_DIRECTORY, run_name)
    os.makedirs(output_dir, exist_ok=True)

    print(f"\n{'='*60}")
    print(f"  Run: {run_name}")
    print(f"{'='*60}")

    with mlflow.start_run(run_name=run_name):
        mlflow.log_params({
            'pretrained_model':           PRETRAINED_MODEL_NAME,
            'per_device_train_batch_size': batch_size,
            'per_device_eval_batch_size':  batch_size,
            'gradient_accumulation_steps': gradient_accumulation_steps,
            'effective_batch_size':        batch_size * gradient_accumulation_steps,
            'learning_rate':               lr,
            'num_train_epochs':            epochs,
            'weight_decay':                weight_decay,
            'warmup_ratio':                warmup_ratio,
            'max_grad_norm':               max_grad_norm,
            'train_size':                  len(train_data),
            'val_size':                    len(val_data),
            'test_size':                   len(test_data),
        })
        mlflow.set_tag("model_type", "MultiTaskLongformer")
        mlflow.set_tag("run_name",   run_name)

        try:
            # Fresh model for each run
            config = LongformerConfig.from_pretrained(PRETRAINED_MODEL_NAME)
            model  = MultiTaskLongformerClass.from_pretrained(
                PRETRAINED_MODEL_NAME,
                config=config,
                class_weights=class_weights
            )

            training_args = TrainingArguments(
                output_dir                  = output_dir,
                eval_strategy               = 'epoch',
                learning_rate               = lr,
                per_device_train_batch_size = batch_size,
                per_device_eval_batch_size  = batch_size,
                num_train_epochs            = epochs,
                weight_decay                = weight_decay,
                label_names                 = label_names,
                max_grad_norm               = max_grad_norm,
                lr_scheduler_type           = lr_scheduler_type,
                warmup_ratio                = warmup_ratio,
                logging_strategy            = 'epoch',
                save_strategy               = 'epoch',
                save_total_limit            = 1,
                load_best_model_at_end      = True,
                metric_for_best_model       = 'eval_f1_mean',
                greater_is_better           = True,
                label_smoothing_factor      = 0,
                report_to                   = 'none',
                gradient_checkpointing      = True,
                gradient_accumulation_steps = gradient_accumulation_steps,
            )

            trainer = MultiTaskTrainer(
                model           = model,
                args            = training_args,
                train_dataset   = train_data,
                eval_dataset    = val_data,
                compute_metrics = compute_metrics,
                data_collator   = data_collator,
                callbacks       = [EarlyStoppingCallback(3), MLflowLoggingCallback()]
            )

            train_result = trainer.train()
            mlflow.log_metrics({
                "final_train_loss":          train_result.training_loss,
                "train_runtime":             train_result.metrics['train_runtime'],
                "train_samples_per_second":  train_result.metrics['train_samples_per_second'],
            })

            # Test evaluation
            test_metrics = trainer.evaluate(test_data)
            mlflow.log_metrics({f"test_{k}": v for k, v in test_metrics.items()})
            mean_f1 = test_metrics.get('eval_f1_mean', 0.0)
            print(f"  → Test mean F1: {mean_f1:.4f}")

            # Save plots with run name in filename
            bar_path = save_bar_chart(test_metrics, run_name, output_dir)
            cm_path  = save_confusion_matrices(model, trainer, test_data, run_name, output_dir)
            mlflow.log_artifact(bar_path, artifact_path="plots")
            mlflow.log_artifact(cm_path,  artifact_path="plots")

            # Save model
            model_save_path = os.path.join(output_dir, "final_model")
            trainer.save_model(model_save_path)
            tokenizer.save_pretrained(os.path.join(output_dir, "tokenizer"))

            all_results.append({
                'run_name':   run_name,
                'batch_size': batch_size,
                'lr':         lr,
                'epochs':     epochs,
                'mean_f1':    mean_f1,
                'test_metrics': test_metrics,
            })

        except Exception as e:
            print(f"  ERROR in run {run_name}: {e}")
            mlflow.log_param("error", str(e))
            all_results.append({
                'run_name': run_name, 'batch_size': batch_size,
                'lr': lr, 'epochs': epochs, 'mean_f1': -1, 'error': str(e)
            })


# ─────────────────────────────────────────────────────────────────────────────
# SUMMARY
# ─────────────────────────────────────────────────────────────────────────────
print(f"\n{'='*60}")
print("SWEEP COMPLETE — Results ranked by mean F1")
print(f"{'='*60}")
all_results.sort(key=lambda x: x['mean_f1'], reverse=True)
for r in all_results:
    print(f"  {r['run_name']:<35} mean F1: {r['mean_f1']:.4f}")

best = all_results[0]
print(f"\nBest run: {best['run_name']} — mean F1: {best['mean_f1']:.4f}")
print(f"  batch_size={best['batch_size']}, lr={best['lr']}, epochs={best['epochs']}")