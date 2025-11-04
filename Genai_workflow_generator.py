#!/usr/bin/env python3

import argparse
import json
import os
import subprocess
from pathlib import Path
from typing import List, Dict, Any

from google import genai
from google.genai import types


# ==========================
# Global config & templates
# ==========================

client = genai.Client()  # switched to aisuite.Client()

SYSTEM_PROMPT_EXTRACTION = """
You are a meticulous scientific workflow extraction agent.
Given a Methods section of a computational or bioinformatics paper,
extract a JSON list of workflow steps.

Return ONLY valid JSON. No commentary, no markdown.

The JSON MUST be a list of objects, each with fields:
- step_id: a short snake_case identifier (string)
- tool: main software or command name used in this step (string)
- input: list of input filenames or logical names (list of strings)
- output: list of output filenames or logical names (list of strings)
- description: natural language description of what this step does (string)
- parameters: key-value dictionary of important parameters (object)
- category: high-level category, one of ["qc", "trimming", "alignment", "quantification", "stats", "other"]

Example minimal JSON (do NOT include this explanation in your output):
[
  {
    "step_id": "fastqc_raw",
    "tool": "fastqc",
    "input": ["raw_reads.fastq.gz"],
    "output": ["fastqc_raw.html"],
    "description": "Quality control of raw reads",
    "parameters": {"threads": "4"},
    "category": "qc"
  }
]
"""

# Snakemake rule template: we will format input/output as Python lists
SNAKEMAKE_RULE_TEMPLATE = '''rule {step_id}:
    input:
{input_block}
    output:
{output_block}
    shell:
        """
        {shell_command}
        """
'''

# Very simple mapping tool -> env YAML contents (you can extend this)
DEFAULT_ENV_TEMPLATES: Dict[str, str] = {
    "fastqc": """name: fastqc
channels:
  - bioconda
  - conda-forge
dependencies:
  - fastqc
""",
    "trim_galore": """name: trim_galore
channels:
  - bioconda
dependencies:
  - trim-galore
""",
    "star": """name: star
channels:
  - bioconda
dependencies:
  - star
""",
    "featurecounts": """name: featurecounts
channels:
  - bioconda
dependencies:
  - subread
""",
    "deseq2": """name: deseq2
channels:
  - bioconda
  - conda-forge
dependencies:
  - bioconductor-deseq2
  - r-base
  - r-tidyverse
""",
}


# ==========================
# Agent 1: extraction agent
# ==========================
def agent_extract_steps(methods_text: str, model: str, project_dir: Path, raw_text=None) -> List[Dict[str, Any]]:
    def call_llm_extract(methods_text: str):
        """Call LLM to extract workflow steps as structured JSON."""
        sys_prompt = SYSTEM_PROMPT_EXTRACTION
        user_contents = []
        user_contents.append(types.Part.from_text(text=methods_text))

        response = client.models.generate_content(
            model=model,
            contents= user_contents,
            config=types.GenerateContentConfig(
                system_instruction=sys_prompt,
            ),
        )   

        # We expect the model to return just JSON text
        raw_text = response.text
        (project_dir / "extracted_steps.json").write_text(raw_text, encoding="utf-8")
        return raw_text
    
    if raw_text is None:
        raw_text = call_llm_extract(methods_text)
    # Parse JSON
    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError as e:
        raise ValueError(f"LLM did not return valid JSON: {e}\nRaw: {raw_text[:500]}")

    if not isinstance(data, list):
        raise ValueError("Expected a JSON list of steps.")

    # Basic normalization: ensure required fields
    normalized = []
    for i, step in enumerate(data):
        if not isinstance(step, dict):
            continue
        step_id = step.get("step_id") or f"step_{i+1}"
        tool = (step.get("tool") or "").strip()
        inp = step.get("input") or []
        out = step.get("output") or []
        desc = step.get("description") or ""
        params = step.get("parameters") or {}
        category = step.get("category") or "other"

        # Normalize input/output types
        if isinstance(inp, str):
            inp = [inp]
        if isinstance(out, str):
            out = [out]

        normalized.append(
            {
                "step_id": step_id,
                "tool": tool.lower(),
                "input": inp,
                "output": out,
                "description": desc,
                "parameters": params,
                "category": category,
            }
        )

    return normalized


# ==========================
# Agent 2: workflow builder
# ==========================

def _format_list_block(name: str, items: List[str]) -> str:
    """Format a Snakemake input/output block with one name.

    Example:
        input:
            "in1",
            "in2",
    """
    if not items:
        return f"        # no {name}"
    lines = [f'        "{it}"' for it in items]
    return "\n".join(lines)


def agent_build_snakemake(steps: List[Dict[str, Any]], project_dir: Path) -> None:
    """Generate a basic Snakefile and config.yaml inside project_dir.

    - Snakefile: one rule per step
    - config.yaml: currently minimal placeholder
    - steps.json: save the steps
    """
    project_dir.mkdir(parents=True, exist_ok=True)
    (project_dir / "envs").mkdir(exist_ok=True)
    (project_dir / "scripts").mkdir(exist_ok=True)
    (project_dir / "data").mkdir(exist_ok=True)
    (project_dir / "results").mkdir(exist_ok=True)

    # Save steps.json for transparency
    (project_dir / "steps.json").write_text(json.dumps(steps, indent=2), encoding="utf-8")

    # Build Snakemake rules
    rule_texts = []
    last_outputs: List[str] = []

    for step in steps:
        step_id = step["step_id"]
        tool = step["tool"] or "echo"
        inp = step["input"]
        out = step["output"]
        params = step["parameters"] or {}

        # create simple CLI param string
        param_str = " ".join([f"--{k} {v}" for k, v in params.items()])

        # Fallback: if no output is specified, create a dummy one
        if not out:
            out = [f"results/{step_id}.done"]

        input_block = _format_list_block("input", inp)
        output_block = _format_list_block("output", out)

        # naive shell command template (user should edit later)
        # we join inputs/outputs with space
        input_files = " ".join(inp) if inp else ""
        output_files = " ".join(out) if out else ""
        shell_command = f"{tool} {param_str} {input_files} > {output_files}".strip()

        rule_body = SNAKEMAKE_RULE_TEMPLATE.format(
            step_id=step_id,
            input_block=input_block,
            output_block=output_block,
            shell_command=shell_command,
        )
        rule_texts.append(rule_body)
        last_outputs = out

    # Create a simple rule all at the top
    all_block = """
rule all:
    input:
"""
    if last_outputs:
        for o in last_outputs:
            all_block += f'\n        "{o}", '
        all_block = all_block.rstrip(", ")  # remove trailing comma
    else:
        all_block += "        # add final targets here "

    snakefile_content = all_block + "\n" + "\n".join(rule_texts)
    (project_dir / "Snakefile").write_text(snakefile_content, encoding="utf-8")

    # Minimal config.yaml as placeholder
    config = {
        "project_name": project_dir.name,
        "notes": "AUTO-GENERATED by genai_workflow_generator. Please edit.",
    }
    (project_dir / "config.yaml").write_text(json.dumps(config, indent=2), encoding="utf-8")


# ==========================
# Agent 3: auto env generator
# ==========================

def agent_generate_envs(steps: List[Dict[str, Any]], project_dir: Path) -> None:
    """Generate envs/<tool>.yaml for known tools.

    This is heuristic: we lower-case tool names and look them up
    in DEFAULT_ENV_TEMPLATES. Unknown tools are skipped with a note.
    """
    env_dir = project_dir / "envs"
    env_dir.mkdir(exist_ok=True)

    used_tools = {step["tool"] for step in steps if step.get("tool")}
    notes = []

    for tool in sorted(used_tools):
        key = tool.lower()
        template = DEFAULT_ENV_TEMPLATES.get(key)
        if template:
            env_path = env_dir / f"{key}.yaml"
            if not env_path.exists():
                env_path.write_text(template, encoding="utf-8")
        else:
            notes.append(f"No default env template for tool: {tool}")

    if notes:
        note_file = project_dir / "envs" / "_AUTO_ENV_NOTES.txt"
        note_file.write_text(" ".join(notes), encoding="utf-8")


# ==========================
# Agent 4: validation (snakemake -n)
# ==========================

def agent_validate_snakemake(project_dir: Path) -> None:
    """Run Snakemake validation inside Docker as requested.

    Command executed:
        docker run --rm -it \
            -v $(pwd):/workflow \
            rnaseq-snakemake \
            snakemake -j4 --use-conda --conda-prefix /workflow/.snakemake/conda
"""

    # Build docker command
    cmd = [
        "docker", "run", "--rm", "-i",
        "-v", f"{project_dir.resolve()}:/workflow",
        "rnaseq-snakemake",
        "snakemake", "-j4", "--use-conda", "--conda-prefix", "/workflow/.snakemake/conda"
    ]

    print("[Validation] Running Snakemake dry-run via Docker...")
    result = subprocess.run(cmd, capture_output=True, text=True)

    print("[Validation] snakemake -n exit code:", result.returncode)
    if result.stdout:
        print("[Validation] STDOUT: ", result.stdout)
    if result.stderr:
        print("[Validation] STDERR: ", result.stderr)


# ==========================
# Agent 5: FAIR / RO-Crate generation
# ==========================

def agent_generate_rocrate(project_dir: Path, project_name: str) -> None:
    """Generate a basic RO-Crate for the project using `rocrate` CLI.

    - rocrate init --exclude .git,.snakemake -c .
    - rocrate add workflow -l snakemake Snakefile

    If rocrate is not installed, print a warning and skip.
    """
    crate_path = project_dir / "ro-crate-metadata.json"

    def run_cmd(cmd: List[str]):
        return subprocess.run(
            cmd,
            cwd=str(project_dir),
            capture_output=True,
            text=True,
            check=False,
        )

    # Check rocrate exists
    try:
        r = run_cmd(["rocrate", "--help"])
        if r.returncode not in (0, 2):
            print("[RO-Crate] rocrate CLI present (help code)")
    except FileNotFoundError:
        print("[RO-Crate] rocrate CLI not found. Skipping crate generation.")
        return

    # Init crate
    print("[RO-Crate] Initializing crate...")
    r1 = run_cmd(["rocrate", "init", "--exclude", ".git,.snakemake", "-c", "."])
    if r1.returncode != 0:
        print("[RO-Crate] init failed:")
        print(r1.stdout)
        print(r1.stderr)
        return

    # Add workflow
    print("[RO-Crate] Adding workflow entity...")
    r2 = run_cmd(["rocrate", "add", "workflow", "-l", "snakemake", "Snakefile"])
    if r2.returncode != 0:
        print("[RO-Crate] add workflow failed:")
        print(r2.stdout)
        print(r2.stderr)
        return

    if crate_path.exists():
        print("[RO-Crate] Generated:", crate_path)
    else:
        print("[RO-Crate] ro-crate-metadata.json not found after commands.")


# ==========================
# CLI entrypoint
# ==========================

def main():
    parser = argparse.ArgumentParser(description="GenAI-driven workflow generator")
    parser.add_argument("methods_file", nargs="?", help="Path to Methods text file")
    parser.add_argument("project_name", nargs="?", help="Name of the project directory to create")
    parser.add_argument("--no-validate", action="store_true", help="Skip snakemake -n validation")
    parser.add_argument("--no-rocrate", action="store_true", help="Skip RO-Crate generation")
    parser.add_argument("--model", nargs="?", help="LLM model to use (default: gpt-4.1-mini)")

    args = parser.parse_args()

    # make directory with project_name
    if args.project_name:
        project_dir = Path(args.project_name)
        project_dir.mkdir(parents=True, exist_ok=True)

    if not args.methods_file or not args.project_name:
        parser.error("methods_file and project_name are required unless --ui is used.")

    methods_path = Path(args.methods_file)
    if not methods_path.exists():
        raise FileNotFoundError(f"Methods file not found: {methods_path}")

    project_dir = Path(args.project_name)


    # Debug mode: use existing extracted_steps.json if present
    debug = True
    debug_raw_text = None
    if debug:
        args.methods_file = "demo_methods.txt"
        args.project_name = "proj"

        extracted_steps_path = project_dir / "extracted_steps.json"
        if extracted_steps_path.exists():
            debug_raw_text = extracted_steps_path.read_text(encoding="utf-8")

    print("[1/4] Reading Methods text...")
    methods_text = methods_path.read_text(encoding="utf-8")

    print("[2/4] Extracting workflow steps via LLM...")
    steps = agent_extract_steps(methods_text, model=args.model, project_dir=project_dir, raw_text=debug_raw_text)
    print(f"  - extracted {len(steps)} steps")

    print("[3/4] Building Snakemake project structure...")
    agent_build_snakemake(steps, project_dir)
    agent_generate_envs(steps, project_dir)
    print(f"  - project created at: {project_dir}")

    if not args.no_validate:
        print("[4/4] Validating generated workflow with snakemake -n...")
        agent_validate_snakemake(project_dir)
    else:
        print("[4/4] Skipping snakemake validation (per --no-validate)")

    if not args.no_rocrate:
        print("[FAIR] Generating RO-Crate metadata...")
        agent_generate_rocrate(project_dir, project_dir.name)
    else:
        print("[FAIR] Skipping RO-Crate generation (per --no-rocrate)")

    print("Done.")


if __name__ == "__main__":
    main()
