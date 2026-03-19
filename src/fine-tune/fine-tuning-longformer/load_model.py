import torch
import torch.nn as nn
from transformers import LongformerModel, LongformerPreTrainedModel, LongformerConfig


class MultiTaskLongformerClass(LongformerPreTrainedModel):

    def __init__(self, config, class_weights=None):
        super().__init__(config)

        self.longformer = LongformerModel(config, add_pooling_layer=False)

        self.CalCam1 = nn.Linear(config.hidden_size, 2)
        self.CalCam2 = nn.Linear(config.hidden_size, 2)
        self.CalCam3 = nn.Linear(config.hidden_size, 2)
        self.CalCam4 = nn.Linear(config.hidden_size, 2)
        self.CalCam5 = nn.Linear(config.hidden_size, 2)
        self.CalCam6 = nn.Linear(config.hidden_size, 2)

        self.dropout = nn.Dropout(config.hidden_dropout_prob)

        self.class_weights = class_weights

        self.init_weights()

    def forward(self, input_ids, attention_mask=None, global_attention_mask=None,
                calcam1_labels=None, calcam2_labels=None,
                calcam3_labels=None, calcam4_labels=None,
                calcam5_labels=None, calcam6_labels=None):

        # Set global attention on [CLS] token (index 0) if not provided
        if global_attention_mask is None:
            global_attention_mask = torch.zeros_like(input_ids)
            global_attention_mask[:, 0] = 1

        outputs = self.longformer(
            input_ids=input_ids,
            attention_mask=attention_mask,
            global_attention_mask=global_attention_mask
        )

        # Pool from [CLS] token (index 0) — Longformer has no pooler layer
        cls_output = self.dropout(outputs[0][:, 0, :])

        CalCam1_logits = self.CalCam1(cls_output)
        CalCam2_logits = self.CalCam2(cls_output)
        CalCam3_logits = self.CalCam3(cls_output)
        CalCam4_logits = self.CalCam4(cls_output)
        CalCam5_logits = self.CalCam5(cls_output)
        CalCam6_logits = self.CalCam6(cls_output)

        loss = None
        if calcam1_labels is not None and calcam2_labels is not None and calcam3_labels is not None \
                and calcam4_labels is not None and calcam5_labels is not None and calcam6_labels is not None:

            def get_loss(logits, labels, weight_idx):
                weight = None
                if self.class_weights is not None:
                    weight = self.class_weights[weight_idx].to(logits.device)
                return nn.CrossEntropyLoss(weight=weight)(logits.view(-1, 2), labels.view(-1))

            loss1 = get_loss(CalCam1_logits, calcam1_labels, 0)
            loss2 = get_loss(CalCam2_logits, calcam2_labels, 1)
            loss3 = get_loss(CalCam3_logits, calcam3_labels, 2)
            loss4 = get_loss(CalCam4_logits, calcam4_labels, 3)
            loss5 = get_loss(CalCam5_logits, calcam5_labels, 4)
            loss6 = get_loss(CalCam6_logits, calcam6_labels, 5)
            loss = (loss1 + loss2 + loss3 + loss4 + loss5 + loss6) / 6

        return (
            loss,
            CalCam1_logits,
            CalCam2_logits,
            CalCam3_logits,
            CalCam4_logits,
            CalCam5_logits,
            CalCam6_logits
        )