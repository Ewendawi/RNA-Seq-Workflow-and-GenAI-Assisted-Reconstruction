FROM continuumio/miniconda3

# Faster conda operations
RUN conda install -y -c conda-forge mamba && \
    conda clean --all --yes

# Install snakemake (no bio tools here!)
RUN mamba install -y -c bioconda -c conda-forge snakemake rocrate && \
    conda clean --all --yes

# Create working directory
WORKDIR /workflow

# Snakemake needs graphviz for DAGs (optional)
RUN mamba install -y -c conda-forge graphviz && conda clean --all -y

# Make conda available inside snakemake runtime
ENV PATH=/opt/conda/bin:$PATH

# Default command (run bash inside container)
CMD ["/bin/bash"]
