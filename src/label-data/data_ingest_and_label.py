import pandas as pd 
import json
import tqdm 
import ollama 
from tqdm import tqdm
from .prompts.conversation_eval_prompt import CONVERSATION_EVAL_PROMPT
from .prompts.system_prompt import SYSTEM_PROMPT

class DataLabel:

    def __init__(self,path_to_data: str,output_path: str,model: str,system_prompt: str,conversation_eval_prompt: str):
        self.data_path=path_to_data
        self.output_path=output_path
        self.system_prompt=system_prompt
        self.conversation_eval_prompt=conversation_eval_prompt
        self.model=model

    def load_data(self):
        """Load CSV with automatic encoding detection"""
        # Try common encodings in order
        encodings = ['utf-8', 'latin-1', 'iso-8859-1', 'cp1252', 'utf-16']
        
        for encoding in encodings:
            try:
                df = pd.read_csv(self.data_path, encoding=encoding)
                print(f"✓ Successfully loaded CSV with encoding: {encoding}")
                return df
            except (UnicodeDecodeError, UnicodeError):
                continue
        
        # If all encodings fail, try with error handling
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
    

    def label_conversation(self,conversation: str):

        prompt=self.create_labelling_prompt(conversation=conversation)

        response = ollama.chat(
        model=self.model,
        messages=[
            {'role': 'system', 'content': self.system_prompt},
            {'role': 'user', 'content': prompt}
        ],
        format='json',
        options={
            'temperature': 0,  # Low temp for consistency
            'num_ctx': 12000
        }
        )

        return json.loads(response['message']['content'])
    
    def load_and_label_conversations_together(self,limit=None):

        df=self.load_data()
        df=df.head(limit)

        if "conversation" not in df.columns:
            raise ValueError(f"Column conversation not found. Available columns: {df.columns.tolist()}")
        
        categories = [
        'cc_opening',
        'cc_agenda_set', 
        'cc_patient_narrative_supported',
        'cc_structure_signposting',
        'cc_summary_checkback',
        'cc_closing_next_steps'
    ]
    
        for cat in categories:
            df[cat] = None

        for idx, row in tqdm(df.iterrows(), total=len(df),desc="Labeling conversations"):
            try:
                conversation = row['conversation']

                labels = self.label_conversation(conversation)

                print(labels)
                
                for cat in categories:
                    df.at[idx, cat] = labels[cat]
                    
            except Exception as e:
                print(f"\nError processing row {idx}: {e}")
                for cat in categories:
                    df.at[idx, cat] = -1  

        df.to_csv(self.output_path, index=False)
        print(f"\nLabeling complete! Results saved to {self.output_path}")
        
        return df



if __name__=="__main__":

    labeldata = DataLabel(
    path_to_data="//workspace//intern-proj-abim//Intern-Project//src//label-data//data_source//AnalysisABIM_BehaviorConvos.csv",  
    output_path="/workspace/intern-proj-abim/Intern-Project/src/label-data/data_source/labeled_conversations_first20.csv",
    model="llama3.3:70b",
    system_prompt=SYSTEM_PROMPT,
    conversation_eval_prompt=CONVERSATION_EVAL_PROMPT
    )
    labeldata.load_and_label_conversations_together(limit=None)
