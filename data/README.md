# data/

Your jobs, recipes, inputs and settings go here. The tool reads this folder
when it starts and when you press **Reload data**.

Everything in this folder except this README is ignored by git, so your own
paths, branch names and server addresses never end up in the repository.

## Start from the examples

Copy the examples in, then change them to your own:

```bat
xcopy /E /I /Y examples\data data
xcopy /E /I /Y examples\resources resources
```

Or copy only the files you want, such as one job and `inputs.yaml`.

## How to lay it out

```
data/
  inputs.yaml               every input any job can ask for (required)
  settings.yaml             shared settings (required)
  settings.local.yaml       this machine's settings; overrides settings.yaml (optional)
  jobs/
    <job_id>.yaml           one file per job; the file name is the job's id
  recipes/
    <recipe_id>.yaml        one file per recipe; the file name is the recipe's id
  last_inputs.local.yaml    written by the tool: the values you used last time
```

- A job lists the inputs it needs by name; each name must be in `inputs.yaml`.
- A recipe's items refer to jobs by id (the file name without `.yaml`).
- Text files a job pastes into other files (for `edit_text_section`'s
  `content_file`) go in `resources/` next to this folder, not in here.

A minimal set to get going:

```yaml
# data/inputs.yaml
platform:
  display: Platform
  type: choice
  choices: [pc, ps5]
  default: pc
```

```yaml
# data/settings.yaml
workspace_root: D:/work/game
max_parallel: 3
```

```yaml
# data/jobs/launch_game.yaml
display: Launch game
inputs: [platform]

data:
  exe: { type: path, value: "${setting.workspace_root}/bin/${input.platform}/Game.exe" }

steps:
  - id: launch
    action: run_exe
    with:
      path: "${data.exe}"
      wait: false
```

The main [README](../README.md) describes every field, action and probe.
