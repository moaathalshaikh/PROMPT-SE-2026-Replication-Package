import os
import json
import pandas as pd
from pathlib import Path
from datetime import datetime

# ===============================
# MODEL CONFIGURATION
# ===============================
# Set MODEL_NAME to one of the following:
#
#   "claude-haiku-4-5-20251001"   → Anthropic Claude Haiku
#   "deepseek-chat"               → DeepSeek Chat
#   "gemini-2.5-flash"            → Google Gemini 2.5 Flash
#
# Then update PROMPT_NAME to match the prompt file you want to use:
#   "P01_Zero_Shot_Closed_Coding"
#   "P02_Multi_Shot_Closed_Coding"
# ===============================

MODEL_NAME  = "claude-haiku-4-5-20251001"
PROMPT_NAME = "P01_Zero_Shot_Closed_Coding"

# ===============================
# API KEY SETUP
# Set your API key as an environment variable before running:
#
#   For Claude:   export ANTHROPIC_API_KEY="your-key"
#   For DeepSeek: export DEEPSEEK_API_KEY="your-key"
#   For Gemini:   export GOOGLE_API_KEY="your-key"
#
# In Google Colab, use the Secrets panel (key icon) to store keys,
# then access them via: os.environ.get("KEY_NAME")
# ===============================

# ===============================
# PATHS
# Update BASE_PATH to match your environment.
# ===============================

BASE_PATH    = "/content/drive/MyDrive/Colab Notebooks/PROMPT_SE_2026"
PROMPT_PATH  = f"{BASE_PATH}/prompts/{PROMPT_NAME}.txt"
DATA_PATH    = f"{BASE_PATH}/data/quotes.csv"
RESULTS_PATH = f"{BASE_PATH}/results"

Path(RESULTS_PATH).mkdir(parents=True, exist_ok=True)

# ===============================
# EXPERIMENT SETTINGS
# ===============================

temperature = 0
BATCH_SIZE  = 20
TOTAL_RUNS  = 10

# ===============================
# CLIENT INITIALIZATION
# ===============================

def get_client():

    if "claude" in MODEL_NAME:
        import anthropic
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            raise ValueError("ANTHROPIC_API_KEY environment variable is not set.")
        return ("anthropic", anthropic.Anthropic(api_key=api_key))

    elif "deepseek" in MODEL_NAME:
        from openai import OpenAI
        api_key = os.environ.get("DEEPSEEK_API_KEY")
        if not api_key:
            raise ValueError("DEEPSEEK_API_KEY environment variable is not set.")
        return ("openai", OpenAI(api_key=api_key, base_url="https://api.deepseek.com"))

    elif "gemini" in MODEL_NAME:
        import google.generativeai as genai
        api_key = os.environ.get("GOOGLE_API_KEY")
        if not api_key:
            raise ValueError("GOOGLE_API_KEY environment variable is not set.")
        genai.configure(api_key=api_key)
        return ("gemini", genai.GenerativeModel(MODEL_NAME))

    else:
        raise ValueError(f"Unknown model: {MODEL_NAME}")


# ===============================
# CALL LLM
# ===============================

def call_llm(client_type, client, prompt_text):

    if client_type == "anthropic":
        response = client.messages.create(
            model=MODEL_NAME,
            max_tokens=4000,
            temperature=temperature,
            messages=[{"role": "user", "content": prompt_text}]
        )
        return response.content[0].text

    elif client_type == "openai":
        response = client.chat.completions.create(
            model=MODEL_NAME,
            max_tokens=4000,
            temperature=temperature,
            messages=[{"role": "user", "content": prompt_text}]
        )
        return response.choices[0].message.content

    elif client_type == "gemini":
        generation_config = {"temperature": temperature, "max_output_tokens": 4000}
        response = client.generate_content(
            prompt_text,
            generation_config=generation_config
        )
        return response.text


# ===============================
# LOAD DATA
# ===============================

print("Loading quotes...")
quotes_df = pd.read_csv(DATA_PATH)
print("Number of quotes:", len(quotes_df))

print("Loading prompt...")
with open(PROMPT_PATH, "r", encoding="utf-8") as f:
    prompt_template = f.read()

client_type, client = get_client()
safe_model_name = MODEL_NAME.replace(".", "_")

print(f"\nModel    : {MODEL_NAME}")
print(f"Prompt   : {PROMPT_NAME}")
print(f"Runs     : {TOTAL_RUNS}")
print(f"Batch    : {BATCH_SIZE}")
print(f"Temp     : {temperature}\n")

# ===============================
# RUN EXPERIMENTS
# ===============================

for RUN_ID in range(1, TOTAL_RUNS + 1):

    print("\n====================================")
    print(f"RUN {RUN_ID}")
    print("====================================\n")

    timestamp   = datetime.now().strftime("%Y%m%d_%H%M%S")
    all_results = []

    print("Processing batches...")

    for start in range(0, len(quotes_df), BATCH_SIZE):

        batch       = quotes_df.iloc[start:start + BATCH_SIZE]
        quotes_text = ""

        for i, row in batch.iterrows():
            quote_id   = row.iloc[0]
            quote_text = row.iloc[1]
            quotes_text += f"Quote {quote_id}: {quote_text}\n"

        expected = len(batch)

        final_prompt = (
            prompt_template
            + "\n\n"
            + quotes_text
            + f"\n\nReturn exactly {expected} JSON objects."
        )

        print(f"Running batch {start + 1} → {start + expected}")

        result_text = call_llm(client_type, client, final_prompt)
        result_text = result_text.replace("```json", "").replace("```", "").strip()

        try:
            batch_results = json.loads(result_text)
            print("Batch results:", len(batch_results))

            for item in batch_results:
                item["model"]  = MODEL_NAME
                item["prompt"] = PROMPT_NAME
                item["run"]    = RUN_ID

            all_results.extend(batch_results)

        except Exception as e:
            print("JSON parse error in batch:", start)
            print(result_text)

    # ===============================
    # SAVE RESULTS
    # ===============================

    result_file = (
        f"{RESULTS_PATH}/{PROMPT_NAME}_{safe_model_name}"
        f"_run{RUN_ID}_{timestamp}.json"
    )

    with open(result_file, "w", encoding="utf-8") as f:
        json.dump(all_results, f, indent=2)

    print("\n------------------------------------")
    print("Total classifications:", len(all_results))
    print("Results saved to:", result_file)
    print("------------------------------------\n")

print("\n====================================")
print("ALL RUNS COMPLETED")
print("====================================")
