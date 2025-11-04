#!/bin/bash

# Directory to store the data
mkdir -p data/raw
cd data/raw

echo "Downloading subsampled Pasilla RNA-Seq FASTQ files..."

# https://zenodo.org/records/6457007

# Control samples
wget -c https://zenodo.org/record/6457007/files/GSM461177_1_subsampled.fastqsanger
wget -c https://zenodo.org/record/6457007/files/GSM461177_2_subsampled.fastqsanger

wget -c https://zenodo.org/record/6457007/files/GSM461178_1.fastqsanger
wget -c https://zenodo.org/record/6457007/files/GSM461178_2.fastqsanger

# # Knockdown samples
wget -c https://zenodo.org/record/6457007/files/GSM461180_1_subsampled.fastqsanger
wget -c https://zenodo.org/record/6457007/files/GSM461180_2_subsampled.fastqsanger

wget -c https://zenodo.org/record/6457007/files/GSM461181_1.fastqsanger
wget -c https://zenodo.org/record/6457007/files/GSM461181_2.fastqsanger

echo "Download finished."

# Rename to .fastq.gz for Snakemake compatibility
echo "Converting to .fastq.gz ..."

for f in *_subsampled.fastqsanger; do
    echo "Compressing $f to $(basename "$f" _subsampled.fastqsanger).fastq.gz"
    gzip -c "$f" > "$(basename "$f" _subsampled.fastqsanger).fastq.gz"
    mv "$f" "$(basename "$f" _subsampled.fastqsanger).fastq"
done

for f in *.fastqsanger; do
    echo "Compressing $f to $(basename "$f" .fastqsanger).fastq.gz"
    pigz -c "$f" > "$(basename "$f" .fastqsanger).fastq.gz"
    mv "$f" "$(basename "$f" .fastqsanger).fastq"
done

echo "Conversion complete."


echo "All files ready in data/raw/"
