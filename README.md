
# RNA-Seq Workflow (Snakemake + Docker + Conda) & GenAI Workflow Generator

This repository contains a fully reproducible **RNA-Seq analysis workflow** implemented using:

* **Snakemake** (rule-based workflow orchestration)
* **Docker** (portable execution environment)
* **Per-rule Conda environments** (tool isolation via `envs/*.yaml`)

The workflow performs:

1. Read quality control (FastQC)
2. Adapter/quality trimming (Trim Galore)
3. Genome alignment (STAR)
4. Gene-level quantification (featureCounts)
5. Differential expression analysis (DESeq2)

This project is designed as a compact, environment-friendly pipeline and serves as a stepping stone for more advanced workflow reconstruction / FAIR workflows / GenAI-driven workflow generation.

> Note: This repository also includes a prototype **GenAI-driven workflow generator** (`Genai_workflow_generator.py`) that can turn a free-text Methods section into a Snakemake project. See the last section for details.

---

# Features

- Fully reproducible end-to-end RNA-Seq pipeline
- Uses **Docker as a unified runtime**
- Uses **Conda environments per rule**
- Clean directory structure, easy to extend
- Automatically generates workflow DAG
- Based on small, fast test dataset (Pasilla subset)
- Ideal for workflow learning, teaching, and research

---

# Directory Structure

```
rnaseq_pipeline/
├── Snakefile
├── config.yaml
├── envs/
│   ├── fastqc.yaml
│   ├── trim_galore.yaml
│   ├── star.yaml
│   ├── featurecounts.yaml
│   └── deseq2.yaml
├── scripts/
│   └── run_deseq2.R
├── data/
│   ├── raw/        # Input FASTQ files
│   └── ref/        # Reference genome + annotation + STAR index
└── results/
    ├── fastqc/
    ├── trimmed/
    ├── star/
    ├── counts/
    └── deseq2/
```

---

# Input Data

This workflow uses the **Pasilla RNA-Seq subset**, a small, fast dataset widely used for RNA-Seq teaching and demonstration.

Download the four FASTQ files:

```
GSM461177_1.fastq.gz   # untreated (pair 1)
GSM461177_2.fastq.gz   # untreated (pair 2)
GSM461180_1.fastq.gz   # treated (pair 1)
GSM461180_2.fastq.gz   # treated (pair 2)
```

Place them in:

```
data/raw/
```

### Reference Genome

Use Drosophila melanogaster (dm6/BDGP6):
- FASTA：Drosophila_melanogaster.BDGP6.dna.toplevel.fa
- GTF：Drosophila_melanogaster.BDGP6.87.gtf

```
data/ref/dm6.fa
data/ref/dm6.gtf
```

STAR index will be auto-generated on first run.

---

# ⚙️ Configuration (`config.yaml`)

Example:

```yaml
samples:
  GSM461177:
    condition: control
    fq1: data/raw/GSM461177_1.fastq.gz
    fq2: data/raw/GSM461177_2.fastq.gz
  GSM461178:
    condition: control
    fq1: data/raw/GSM461178_1.fastq.gz
    fq2: data/raw/GSM461178_2.fastq.gz
  GSM461180:
    condition: knockdown
    fq1: data/raw/GSM461180_1.fastq.gz
    fq2: data/raw/GSM461180_2.fastq.gz
  GSM461181:
    condition: knockdown
    fq1: data/raw/GSM461181_1.fastq.gz
    fq2: data/raw/GSM461181_2.fastq.gz

reference:
  fasta: data/ref/dm6.fa
  gtf: data/ref/dm6.gtf
  star_index: data/ref/star_index

params:
  star_threads: 4

```

---

# Running the Workflow with Docker

Build the Docker image:

```bash
docker build -t rnaseq-snakemake .
```

Run the workflow:

```bash
docker run --rm -it \
  -v $(pwd):/workflow \
  rnaseq-snakemake \
  bash
```

```bash
snakemake -j4 --use-conda --conda-prefix /workflow/.snakemake/conda
```


This will:

* Create conda environments from `envs/*.yaml`
* Run all rules in isolation
* Build STAR index (if needed)
* Produce all results under `results/`

---

# Generating the Workflow DAG

```bash
docker run --rm -it \
  -v $(pwd):/workflow \
  rnaseq-snakemake \
  snakemake --dag | dot -Tpng > dag.png
```

---

# Output

Results will be placed in:

```
results/
├── fastqc/                   # QC reports
├── trimmed/                  # Cleaned FASTQ files
├── star/                     # BAM alignment results
├── counts/                   # Gene-level quantification
├── deseq2/                   # DE results (CSV)
├── multiqc/                  # MultiQC reports
└── ro-crate-metadata.json    # RO-Crate metadata
```

Final DESeq2 output:

```
results/deseq2/diffexp_results.csv
```

Get Volcano plot:

```bash
python volcano_plot.py
```

Volcano plot (example):

![volcano_plot.png](volcano_plot.png)

---

# Workflow Overview

Pipeline structure:

```
FastQC → TrimGalore → STAR → featureCounts → DESeq2 -> RO-Crate
```

Generated DAG (example):

![dag.png](dag.png)

---

# Extending This Workflow

This repository also includes a prototype **GenAI‑driven workflow generator** in `Genai_workflow_generator.py`, which can turn a free‑text Methods section into a Snakemake project.

## GenAI Workflow Generator (`Genai_workflow_generator.py`)

### What it does

- Reads a Methods section text file (e.g. `methods.txt`).
- Calls an LLM (via Google GenAI) to extract structured workflow steps as JSON (`extracted_steps.json`).
- Generates a Snakemake project directory with a T1‑style layout:
```
<project_name>/
├──Snakefile
├──config.yaml
├──envs/
├──scripts/
├──data/
├──results/
├──steps.json
```
- Auto‑generates simple per‑tool Conda env files under `envs/` for known tools (FastQC, Trim Galore, STAR, featureCounts, DESeq2).
- Optionally validates the generated workflow via `snakemake -n` inside the `rnaseq-snakemake` Docker image.
- Optionally generates a basic FAIR RO‑Crate (`ro-crate-metadata.json`).

### Requirements

- Python 3.9+
- Google GenAI Python SDK:

```bash
pip install google-genai

# Optional (for RO‑Crate support):
pip install rocrate
```
Basic usage

```bash
export GEMINI_API_KEY="YOUR_API_KEY"

python Genai_workflow_generator.py METHODS.txt my_project \
  --model gemini-1.5-flash
```

- `METHODS.txt`: plain‑text Methods section describing a computational / bioinformatics workflow.
- `my_project`: name of the output project directory to create.
- `--model`: LLM model name to use.
- `--no-validate`: skip Snakemake dry‑run validation inside Docker.
- `--no-rocrate`: skip RO‑Crate metadata generation.

After running, you will get a new Snakemake project under my_project/ that you can inspect, edit, and execute with the same Docker + Conda setup described earlier in this README.