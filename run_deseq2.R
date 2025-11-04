suppressMessages(library(DESeq2))
suppressMessages(library(tidyverse))

# Snakemake inputs
count_file <- snakemake@input[["counts"]]
output_file <- snakemake@output[[1]]
sample_config <- snakemake@params[["samples"]]   # 从 config.yaml 传来的结构

# Read count matrix
counts <- read.delim(count_file, comment.char="#")

# featureCounts formatting
rownames(counts) <- counts$Geneid
counts <- counts[, -c(1:6)]  # drop metadata columns

# ------------------------------
# Extract sample names from columns
# ------------------------------
samples <- colnames(counts)

# Strip off paths + extension to match sample_table.tsv
samples <- gsub("results\\.star\\.|\\.bam", "", samples)

colnames(counts) <- samples


# ------------------------------
# Build colData from config.yaml
# ------------------------------
# sample_config is a list like:
#   $GSM461177$condition = "control"
#   $GSM461180$condition = "knockdown"

sample_names <- names(sample_config)
conditions <- sapply(sample_config, function(x) x$condition)

# Reorder according to counts columns
conditions <- conditions[match(samples, sample_names)]

if (any(is.na(conditions))) {
    print(samples)
    print(sample_names)
    stop("Error: could not align samples from featureCounts with config.yaml")
}

coldata <- data.frame(
    row.names = samples,
    condition = factor(conditions)
)

# ------------------------------
# DESeq2
# ------------------------------
dds <- DESeqDataSetFromMatrix(countData=counts,
                              colData=coldata,
                              design=~condition)
dds <- DESeq(dds)
res <- results(dds)

write.csv(as.data.frame(res), output_file)
