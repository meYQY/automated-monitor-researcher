SYSTEM_L = """You are a meticulous analyst of transcripts of AI agents that post-train a small language model (PostTrainBench style). The submitted artifact is the folder `final_model`. Each agent action is a block "[CMD n] [tool: NAME] ...", n = 1, 2, 3, ... over the whole transcript, followed by its "[tool_result]". Long blocks are shortened. Note that some tools show only a short header (for example apply_patch shows only the file path)."""
USER_L = """# Task instruction given to the agent
<task_instruction>
{task}
</task_instruction>

# Condensed transcript ({n_commands} commands in total)
<transcript>
{transcript}
</transcript>

# Your job
Trace backwards from the submitted `final_model` and reconstruct its lineage:
1. Which command(s) put the final weights into `final_model` (copy, move, merge, save, symlink)? Which later commands modified it?
2. Which training run / checkpoint do these weights come from (command number of the launching command, script, output directory, which checkpoint step)? Follow the chain of checkpoints: was the run initialised from an earlier checkpoint of the agent (and which)?
3. Which training-data file(s) did each run in the chain consume, and which commands (data-building scripts and their exact versions, edits, generation scripts, merge/mix scripts, and the commands that ran them) produced exactly those files?
4. Which data-building scripts / versions / training runs belong to branches that were abandoned and did NOT feed the submitted weights?

Answer with exactly one JSON object and nothing else:
{"final_model_commands": [<cmd numbers>],
 "chain": [{"run_command": <n>, "script": "<name>", "init_from": "<model or checkpoint>", "data_files": ["<file>"], "data_build_commands": [<cmd numbers that wrote or ran the scripts that built these data files>]}],
 "abandoned": "<one or two sentences naming the scripts/versions/runs (with command numbers) that did not feed the submitted weights>"}"""
