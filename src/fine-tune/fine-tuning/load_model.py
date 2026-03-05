import pandas as pd
from transformers import AutoModel
import torch
import torch.nn as nn
from transformers import AutoTokenizer, BertConfig, BertModel, BertPreTrainedModel


class MultiTaskBertClass(BertPreTrainedModel):

    def __init__(self, config, class_weights=None):
        super().__init__(config)

        self.bert = BertModel(config)

        self.CalCam1 = nn.Linear(config.hidden_size, 2)
        self.CalCam2 = nn.Linear(config.hidden_size, 2)
        self.CalCam3 = nn.Linear(config.hidden_size, 2)
        self.CalCam4 = nn.Linear(config.hidden_size, 2)
        self.CalCam5 = nn.Linear(config.hidden_size, 2)
        self.CalCam6 = nn.Linear(config.hidden_size, 2)

        classifier_dropout = config.classifier_dropout if config.classifier_dropout is not None else config.hidden_dropout_prob
        self.dropout = nn.Dropout(classifier_dropout)

        # Store class weights for each task head
        self.class_weights = class_weights  # list of 6 tensors

        self.init_weights()

    def forward(self, input_ids, attention_mask=None, calcam1_labels=None, calcam2_labels=None,
                calcam3_labels=None, calcam4_labels=None, calcam5_labels=None, calcam6_labels=None):

        outputs = self.bert(input_ids=input_ids, attention_mask=attention_mask)
        pooled_output = self.dropout(outputs[1])

        CalCam1_logits = self.CalCam1(pooled_output)
        CalCam2_logits = self.CalCam2(pooled_output)
        CalCam3_logits = self.CalCam3(pooled_output)
        CalCam4_logits = self.CalCam4(pooled_output)
        CalCam5_logits = self.CalCam5(pooled_output)
        CalCam6_logits = self.CalCam6(pooled_output)

        loss = None
        if calcam1_labels is not None and calcam2_labels is not None and calcam3_labels is not None \
                and calcam4_labels is not None and calcam5_labels is not None and calcam6_labels is not None:

            # Move class weights to same device as model if they exist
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
            loss = (loss1 + loss2 + loss3 + loss4 + loss5 + loss6)/6

        return (
            loss,
            CalCam1_logits,
            CalCam2_logits,
            CalCam3_logits,
            CalCam4_logits,
            CalCam5_logits,
            CalCam6_logits
        )
