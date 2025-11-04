import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# 1. Load DESeq2 result
df = pd.read_csv("results/deseq2/diffexp_results.csv")

# Drop rows with missing values
df = df.dropna(subset=["log2FoldChange", "pvalue"])

# 2. Compute -log10(pvalue)
df["neglog10p"] = -np.log10(df["pvalue"])

# 3. Volcano Plot
plt.figure(figsize=(8, 7))

plt.scatter(
    df["log2FoldChange"],
    df["neglog10p"],
    s=10,         # point size
    alpha=0.6     # transparency
)

plt.xlabel("log2 fold change")
plt.ylabel("-log10(p-value)")
plt.title("Volcano plot (DESeq2 results)")

# Optional: draw reference lines
plt.axvline(x=1, linestyle="--", linewidth=1)
plt.axvline(x=-1, linestyle="--", linewidth=1)
plt.axhline(y=-np.log10(0.05), linestyle="--", linewidth=1)

plt.tight_layout()
plt.savefig("volcano_plot.png", dpi=300)
