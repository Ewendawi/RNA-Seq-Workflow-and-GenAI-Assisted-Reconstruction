###############################################
# Load config
###############################################
configfile: "config.yaml"

SAMPLES = list(config["samples"].keys())

###############################################
# Rule: default target
###############################################
rule all:
    input:
        "results/deseq2/diffexp_results.csv",
        "results/ro-crate-metadata.json",
        "results/multiqc/multiqc_report.html"


###############################################
# FastQC
###############################################
rule fastqc:
    input: lambda wildcards: config["samples"][wildcards.sample]["fq1"]
    output: "results/fastqc/{sample}_1_fastqc.html"
    conda: "envs/fastqc.yaml"
    shell:
        """
        fastqc {input} -o results/fastqc
        """

###############################################
# Trim Galore
###############################################
rule trim_galore:
    input:
        fq1=lambda wc: config["samples"][wc.sample]["fq1"],
        fq2=lambda wc: config["samples"][wc.sample]["fq2"]
    output:
        "results/trimmed/{sample}_1_val_1.fq.gz",
        "results/trimmed/{sample}_2_val_2.fq.gz"
    conda: "envs/trim_galore.yaml"
    shell:
        """
        trim_galore --paired {input.fq1} {input.fq2} -o results/trimmed
        """

###############################################
# STAR genome index (only run once)
###############################################
rule star_index:
    input:
        fasta=config["reference"]["fasta"],
        gtf=config["reference"]["gtf"]
    output:
        directory(config["reference"]["star_index"])
    conda: "envs/star.yaml"
    shell:
        """
        mkdir -p {output}
        STAR --runMode genomeGenerate \
             --genomeDir {output} \
             --genomeFastaFiles {input.fasta} \
             --sjdbGTFfile {input.gtf} \
             --runThreadN 4
        """

###############################################
# STAR alignment
###############################################
rule star_align:
    input:
        reads1="results/trimmed/{sample}_1_val_1.fq.gz",
        reads2="results/trimmed/{sample}_2_val_2.fq.gz",
        index=config["reference"]["star_index"]
    output:
        bam="results/star/{sample}.bam"
    conda: "envs/star.yaml"
    shell:
        """
        STAR --genomeDir {input.index} \
             --readFilesIn {input.reads1} {input.reads2} \
             --readFilesCommand zcat \
             --outSAMtype BAM SortedByCoordinate \
             --outFileNamePrefix results/star/{wildcards.sample}_

        mv results/star/{wildcards.sample}_Aligned.sortedByCoord.out.bam {output.bam}
        """

###############################################
# featureCounts
###############################################
rule featurecounts:
    input:
        bam=expand("results/star/{sample}.bam", sample=SAMPLES),
        gtf=config["reference"]["gtf"]
    output:
        "results/counts/gene_counts.txt"
    conda: "envs/featurecounts.yaml"
    shell:
        """
        featureCounts -p -a {input.gtf} \
                      -o {output} \
                      {input.bam}
        """

###############################################
# DESeq2
###############################################
rule deseq2:
    input:
        counts="results/counts/gene_counts.txt"
    output:
        "results/deseq2/diffexp_results.csv"
    params:
        samples=config["samples"]
    conda: "envs/deseq2.yaml"
    script: "run_deseq2.R"


###############################################
# RO-Crate metadata generation
###############################################
rule ro_crate:
    input:
        workflow="Snakefile",
        result="results/deseq2/diffexp_results.csv"
    output:
        "results/ro-crate-metadata.json"
    shell:
        r"""
        # install RO-Crate, exclude .git and .snakemake directories
        rocrate init --exclude .git,.snakemake -c .

        # Register the Snakemake workflow as a ComputationalWorkflow (language = snakemake)
        rocrate add workflow -l snakemake {input.workflow}
        """


###############################################
# MultiQC summary report
###############################################
rule multiqc:
    input:
        expand("results/fastqc/{sample}_1_fastqc.html", sample=SAMPLES)
    output:
        html="results/multiqc/multiqc_report.html"
    conda:
        "envs/multiqc.yaml"
    shell:
        r"""
        mkdir -p results/multiqc
        multiqc results -o results/multiqc
        """
