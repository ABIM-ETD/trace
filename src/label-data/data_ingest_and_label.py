import pandas as pd 
import json
import tqdm 
import ollama 
from tqdm import tqdm
from .prompts.conversation_eval_prompt import CONVERSATION_EVAL_PROMPT
from .prompts.system_prompt import SYSTEM_PROMPT

class DataLabel:

    def __init__(self, path_to_data: str, output_path: str, models: list[str], system_prompt: str, conversation_eval_prompt: str):
        self.data_path = path_to_data
        self.output_path = output_path
        self.system_prompt = system_prompt
        self.conversation_eval_prompt = conversation_eval_prompt
        self.models = models

    def load_data(self):
        """Load CSV with automatic encoding detection"""
        encodings = ['utf-8', 'latin-1', 'iso-8859-1', 'cp1252', 'utf-16']
        
        for encoding in encodings:
            try:
                df = pd.read_csv(self.data_path, encoding=encoding)
                print(f"✓ Successfully loaded CSV with encoding: {encoding}")
                return df
            except (UnicodeDecodeError, UnicodeError):
                continue
        
        print("⚠ Standard encodings failed, using error='ignore'")
        df = pd.read_csv(self.data_path, encoding='utf-8', on_error='ignore', engine='python')
        print("✓ Loaded CSV with error='ignore' - some characters may have been skipped")
        return df
    
    def create_labelling_prompt(self, conversation: str):
        return f"""{self.conversation_eval_prompt}

        ---

        ## CONVERSATION TO EVALUATE:

        {conversation}

        ---

        Please provide your evaluation as JSON only, with no additional text."""
    

    def label_conversation_single_model(self, conversation: str, model: str):
        """Get labels from a single model."""
        prompt = self.create_labelling_prompt(conversation=conversation)

        response = ollama.chat(
            model=model,
            messages=[
                {'role': 'system', 'content': self.system_prompt},
                {'role': 'user', 'content': prompt}
            ],
            format='json',
            options={
                'temperature': 0,
                'num_ctx': 12000
            }
        )

        return json.loads(response['message']['content'])
    
    def load_and_label_conversations_together(self, limit=None):

        df = self.load_data()
        if limit:
            df = df.head(limit)

        if "conversation" not in df.columns:
            raise ValueError(f"Column conversation not found. Available columns: {df.columns.tolist()}")
        
        # Create columns for each model's output
        # Expected JSON keys from models
        base_keys = ['cc_opening', 'cc_opening_rationale']
        
        for model in self.models:
            # Extract simple model name (e.g., "llama3.3:70b" -> "llama")
            if "llama" in model.lower():
                model_name = "llama"
            elif "qwen" in model.lower():
                model_name = "qwen"
            elif "deepseek" in model.lower():
                model_name = "deepseek"
            else:
                model_name = model.split(':')[0]
            
            # Create columns: cc_opening_llama, cc_opening_rationale_llama, etc.
            df[f'cc_opening_{model_name}'] = None
            df[f'cc_opening_rationale_{model_name}'] = None

        for idx, row in tqdm(df.iterrows(), total=len(df), desc="Labeling conversations"):
            try:
                conversation = row['conversation']
                
                # Get labels from each model
                for model in self.models:
                    try:
                        labels = self.label_conversation_single_model(conversation, model)
                        print(f"  [{model}] → {labels}")
                        
                        # Determine model name
                        if "llama" in model.lower():
                            model_name = "llama"
                        elif "qwen" in model.lower():
                            model_name = "qwen"
                        elif "deepseek" in model.lower():
                            model_name = "deepseek"
                        else:
                            model_name = model.split(':')[0]
                        
                        # Store the labels in model-specific columns
                        df.at[idx, f'cc_opening_{model_name}'] = labels.get('cc_opening', -1)
                        df.at[idx, f'cc_opening_rationale_{model_name}'] = labels.get('cc_opening_rationale', '')
                        
                    except Exception as e:
                        print(f"  [{model}] ERROR: {e}")
                        # Determine model name for error case
                        if "llama" in model.lower():
                            model_name = "llama"
                        elif "qwen" in model.lower():
                            model_name = "qwen"
                        elif "deepseek" in model.lower():
                            model_name = "deepseek"
                        else:
                            model_name = model.split(':')[0]
                        
                        df.at[idx, f'cc_opening_{model_name}'] = -1
                        df.at[idx, f'cc_opening_rationale_{model_name}'] = ''

            except Exception as e:
                print(f"\nError processing row {idx}: {e}")
                # Set all model columns to error values
                for model in self.models:
                    if "llama" in model.lower():
                        model_name = "llama"
                    elif "qwen" in model.lower():
                        model_name = "qwen"
                    elif "deepseek" in model.lower():
                        model_name = "deepseek"
                    else:
                        model_name = model.split(':')[0]
                    
                    df.at[idx, f'cc_opening_{model_name}'] = -1
                    df.at[idx, f'cc_opening_rationale_{model_name}'] = ''

        df.to_csv(self.output_path, index=False)
        print(f"\nLabeling complete! Results saved to {self.output_path}")
        
        return df



if __name__ == "__main__":

    labeldata = DataLabel(
        path_to_data="//workspace//intern-proj-abim//Intern-Project//src//label-data//data_source//AnalysisABIM_BehaviorConvos.csv",  
        output_path="/workspace/intern-proj-abim/Intern-Project/src/label-data/data_source/labeled_conversations_all_models.csv",
        models=["llama3.3:70b", "qwen3-next:80b", "deepseek-r1:14b"],
        system_prompt=SYSTEM_PROMPT,
        conversation_eval_prompt=CONVERSATION_EVAL_PROMPT
    )
    labeldata.load_and_label_conversations_together(limit=None)