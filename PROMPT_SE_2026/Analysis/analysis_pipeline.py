import os
import pandas as pd
import numpy as np
import seaborn as sns
import matplotlib.pyplot as plt

from sklearn.metrics import cohen_kappa_score, classification_report
from scipy.stats import wilcoxon, levene

# ===============================
# create result folders
# ===============================

os.makedirs("Analysis_results/tables", exist_ok=True)
os.makedirs("Analysis_results/figures", exist_ok=True)

# ===============================
# load datasets
# ===============================

df = pd.read_csv("dataset_llm_runs.csv")
gold = pd.read_csv("gold_labels.csv")

print("Runs dataset:", df.shape)
print("Gold labels:", gold.shape)

# ===============================
# normalize quote id
# ===============================

df["quote_id"] = (
    df["quote_id"]
    .astype(str)
    .str.extract(r'(\d+)')
    .astype(int)
)

gold["quote_id"] = (
    gold["quote_id"]
    .astype(str)
    .str.extract(r'(\d+)')
    .astype(int)
)

# ===============================
# merge human labels
# ===============================

df = df.merge(gold, on="quote_id", how="left")

assert df["gold_label"].isna().sum() == 0

print("Merged dataset:", df.shape)

# ===============================
# clean labels
# ===============================

df["category"] = df["category"].str.replace("/", " or ")
df["gold_label"] = df["gold_label"].str.replace("/", " or ")

# ===============================
# auto detect experiment structure
# ===============================

models = sorted(df["model"].unique())
prompts = sorted(df["prompt"].unique())
runs = sorted(df["run"].unique())

print("Models:", models)
print("Prompts:", prompts)
print("Runs:", runs)

# ===============================
# TABLE 1 — KAPPA SUMMARY
# ===============================

records = []

for model in models:
    for prompt in prompts:

        sub = df[(df.model == model) & (df.prompt == prompt)]

        kappas = []

        for r in runs:

            run_data = sub[sub.run == r]

            k = cohen_kappa_score(
                run_data["gold_label"],
                run_data["category"]
            )

            kappas.append(k)

        records.append({
            "model": model,
            "prompt": prompt,
            "mean_kappa": np.mean(kappas),
            "sd_kappa": np.std(kappas),
            "min_kappa": np.min(kappas),
            "max_kappa": np.max(kappas)
        })

kappa_df = pd.DataFrame(records)

kappa_df.to_csv(
    "Analysis_results/tables/table_kappa_summary.csv",
    index=False
)

print("Table 1 saved")

# ===============================
# TABLE 2 — WILCOXON TEST
# ===============================

rows = []

for model in models:

    p01 = df[(df.model == model) &
             (df.prompt.str.contains("P01"))]

    p02 = df[(df.model == model) &
             (df.prompt.str.contains("P02"))]

    k1 = []
    k2 = []

    for r in runs:

        r1 = p01[p01.run == r]
        r2 = p02[p02.run == r]

        k1.append(cohen_kappa_score(
            r1["gold_label"], r1["category"]
        ))

        k2.append(cohen_kappa_score(
            r2["gold_label"], r2["category"]
        ))

    stat, p = wilcoxon(k1, k2)

    rows.append({
        "model": model,
        "mean_P01": np.mean(k1),
        "mean_P02": np.mean(k2),
        "delta_kappa": np.mean(k2) - np.mean(k1),
        "W": stat,
        "p_value": p
    })

wilcoxon_df = pd.DataFrame(rows)

wilcoxon_df.to_csv(
    "Analysis_results/tables/table_wilcoxon_prompt_effect.csv",
    index=False
)

print("Table 2 saved")

# ===============================
# TABLE 3 — MODEL STABILITY
# ===============================

stab_rows = []

for model in models:
    for prompt in prompts:

        sub = df[(df.model == model) &
                 (df.prompt == prompt)]

        kappas = []

        for r in runs:

            run_data = sub[sub.run == r]

            kappas.append(
                cohen_kappa_score(
                    run_data["gold_label"],
                    run_data["category"]
                )
            )

        stab_rows.append({
            "model": model,
            "prompt": prompt,
            "sd_kappa": np.std(kappas)
        })

stability_df = pd.DataFrame(stab_rows)

stability_df.to_csv(
    "Analysis_results/tables/table_model_stability.csv",
    index=False
)

print("Table 3 saved")

# ===============================
# TABLE 4 — BIAS ANALYSIS
# ===============================

gold_dist = df.drop_duplicates("quote_id")["gold_label"].value_counts()

bias_rows = []

for model in models:

    for prompt in prompts:

        sub = df[(df.model == model) &
                 (df.prompt == prompt)]

        maj = sub.groupby("quote_id")["category"].agg(lambda x: x.mode()[0])

        counts = maj.value_counts()

        for cat in gold_dist.index:

            model_c = counts.get(cat, 0)
            human_c = gold_dist.get(cat, 1)

            bias_rows.append({
                "model": model,
                "prompt": prompt,
                "category": cat,
                "model_count": model_c,
                "human_count": human_c,
                "bias_ratio": model_c / human_c
            })

bias_df = pd.DataFrame(bias_rows)

bias_df.to_csv(
    "Analysis_results/tables/table_bias_ec.csv",
    index=False
)

print("Table 4 saved")

# ===============================
# FIGURE 2 — KAPPA DISTRIBUTION
# ===============================

kappa_plot = []

for model in models:
    for prompt in prompts:

        sub = df[(df.model == model) &
                 (df.prompt == prompt)]

        for r in runs:

            run_data = sub[sub.run == r]

            k = cohen_kappa_score(
                run_data["gold_label"],
                run_data["category"]
            )

            kappa_plot.append({
                "model": model,
                "prompt": prompt,
                "run": r,
                "kappa": k
            })

kp = pd.DataFrame(kappa_plot)

plt.figure(figsize=(8,5))

sns.boxplot(
    data=kp,
    x="model",
    y="kappa",
    hue="prompt"
)

plt.title("Cohen κ Distribution Across Runs")
plt.ylabel("κ agreement")

plt.savefig(
    "Analysis_results/figures/figure_kappa_distribution.png",
    dpi=300,
    bbox_inches="tight"
)

# ===============================
# FIGURE 4 — MODEL STABILITY
# ===============================

plt.figure(figsize=(8,5))

sns.barplot(
    data=stability_df,
    x="model",
    y="sd_kappa",
    hue="prompt"
)

plt.title("Intra-model Stability (SD κ)")
plt.ylabel("SD of κ")

plt.savefig(
    "Analysis_results/figures/figure_model_stability.png",
    dpi=300,
    bbox_inches="tight"
)

# ===============================
# FIGURE 3 — BIAS COMPARISON
# ===============================

ec = bias_df[bias_df["category"] == "Expressing concerns"]

plt.figure(figsize=(8,5))

sns.barplot(
    data=ec,
    x="model",
    y="bias_ratio",
    hue="prompt"
)

plt.title("Expressing Concerns Bias Ratio")

plt.savefig(
    "Analysis_results/figures/figure_bias_ec.png",
    dpi=300,
    bbox_inches="tight"
)

# ===============================
# FIGURE 5 — F1 HEATMAP
# ===============================

heat_rows = []

for model in models:

    sub = df[df.model == model]

    maj = sub.groupby("quote_id")["category"].agg(lambda x: x.mode()[0])
    gold_labels = sub.drop_duplicates("quote_id")["gold_label"]

    report = classification_report(
        gold_labels,
        maj,
        output_dict=True
    )

    for c in report:

        if c not in ["accuracy", "macro avg", "weighted avg"]:

            heat_rows.append({
                "model": model,
                "class": c,
                "f1": report[c]["f1-score"]
            })

heat = pd.DataFrame(heat_rows)

pivot = heat.pivot(
    index="model",
    columns="class",
    values="f1"
)

plt.figure(figsize=(10,5))

sns.heatmap(
    pivot,
    annot=True,
    cmap="RdYlGn"
)

plt.title("Per-Class F1 Score")

plt.savefig(
    "Analysis_results/figures/figure_f1_heatmap.png",
    dpi=300,
    bbox_inches="tight"
)

print("\nAnalysis complete.")