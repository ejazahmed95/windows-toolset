# Toolset

Run the things you would otherwise do by hand (sync, generate projects, build,
patch a config file, launch) from one button, and see what is happening while
they run.

Everything the tool can do is described in YAML data files. Every kind of
action is one small Python file. The window is built with
[Dear PyGui](https://github.com/hoffstadt/DearPyGui).

- **Data says what, code says how.** A job file never contains code. An action
  file never contains paths, branch names or addresses.
- **Adding something means adding one file.** A new action is a new file in
  `actions/`. A new job is a new file in `data/jobs/`. There is no list to
  register it in.

Made for Windows (Perforce, git, IncrediBuild, batch files, `tasklist`).

## Contents

- [Quick start](#quick-start)
- [Words](#words)
- [Data files](#data-files)
- [Inputs](#inputs)
- [Settings](#settings)
- [Placeholders and conditions](#placeholders-and-conditions)
- [Jobs](#jobs)
- [Recipes](#recipes)
- [Supported actions](#supported-actions)
- [Supported probes](#supported-probes)
- [The window](#the-window)
- [Example walkthroughs](#example-walkthroughs)
- [Adding an action or a probe](#adding-an-action-or-a-probe)
- [License](#license)
- [Folder layout](#folder-layout)

## Quick start

Tested with Python 3.14; 3.13 or newer should work.

```bat
py -3.14 -m venv venv
venv\Scripts\pip install -r requirements.txt

:: Start from the examples. Your files in data\ and resources\ are not committed.
xcopy /E /I /Y examples\data data
xcopy /E /I /Y examples\resources resources

venv\Scripts\python toolset.py
```

Then create `data\settings.local.yaml` with this machine's values (the same
names as `data\settings.yaml`; the local file wins):

```yaml
workspace_root: D:/work/game
p4_servers:
  game:   { port: ssl:your-game-server:1666, user: your.name, workspace: your-game-ws }
  engine: { port: your-engine-server:1666, user: your.name, workspace: your-engine-ws }
tools_repo: D:/work/tools
probes_dir: D:/work/toolset/resources/probes
p4v_path: C:/Program Files/Perforce/p4v.exe
build_console: C:/Program Files (x86)/IncrediBuild/BuildConsole.exe
```

A name in the local file replaces the whole value, so list every p4 server
there, not only the one you change.

The example jobs use made-up paths (`//depot/<branch>/source/...`,
`build/Game.sln`, `GenerateProjects.bat`, `bin/<platform>/<config>/Game.exe`).
Change the `data:` part of each job to your real ones, and press **Dry run**
first: it lists every command without running anything.

## Words

| Word | What it is | Where it lives |
|---|---|---|
| **Input** | A value you pick before a run (branch, platform, online?) | `data/inputs.yaml` |
| **Setting** | A per-machine value (workspace root, path to P4V or BuildConsole) | `data/settings.yaml`, `data/settings.local.yaml` |
| **Probe** | A value the tool reads from the machine, such as the exit code of a small batch file | declared in a job; code in `probes/`, batch files in `resources/probes/` |
| **Data** | A job's own values, built from inputs, settings, probes and other data | the `data:` block of a job |
| **Action** | One kind of thing the tool can do (run an exe, sync p4, edit a file) | `actions/<name>.py` |
| **Step** | One action with its parameters, inside a job | the `steps:` list of a job |
| **Job** | Inputs + data + a list of steps, run in order | `data/jobs/<job>.yaml` |
| **Recipe** | Several jobs with dependencies; jobs that do not depend on each other run at the same time | `data/recipes/<recipe>.yaml` |
| **Run** | One execution of a job or recipe, with its log and state | `runs/<time>-<name>/` |
| **Resource** | A text file a job uses, such as a snippet to paste into a config file | `resources/` |

## Data files

Your data lives in `data/` and `resources/`. Only their README files are in
the repository; everything you put there stays local. `examples/` holds a
working set to copy from, and [data/README.md](data/README.md) shows a minimal
one.

```
data/
  inputs.yaml            every input any job can ask for
  settings.yaml          shared settings
  settings.local.yaml    this machine's settings, overrides settings.yaml
  last_inputs.local.yaml the values you used last time (written by the tool)
  jobs/*.yaml            one file per job; the file name is the job id
  recipes/*.yaml         one file per recipe; the file name is the recipe id
resources/               text files jobs refer to
runs/                    one folder per run: log.txt and state.yaml
```

Files are read as YAML 1.2: only `true` and `false` are booleans (`yes`, `no`,
`on`, `off` stay text). Comments are allowed. Put a value in quotes when it
starts with `$`, `[`, `{`, `'` or `-`, or contains `: `. Write paths with `/`;
the tool converts them.

Problems in the data files (an unknown input, an unknown action, a missing or
misspelled parameter, a dependency loop) are listed on the Home page when the
tool loads, not halfway through a run.

## Inputs

Inputs are defined once, in `data/inputs.yaml`, and jobs refer to them by name.
Two jobs in a recipe that both need `branch` share it, so it is asked once.

```yaml
branch:
  display: Branch
  type: text
  default: main

platform:
  display: Platform
  type: choice
  choices: [pc, ps5, xbox]
  default: pc

online:
  display: Online?
  type: bool
  default: true

sync_label:
  display: Sync label
  type: text
  default: ""
  required: false
  help: p4 label to sync to. Empty means latest.
```

| Field | Meaning |
|---|---|
| `display` | The label shown in the form |
| `type` | `text`, `bool`, `choice`, `int` or `path` |
| `choices` | The options of a `choice` input |
| `default` | The value the form starts with (until you have used it once) |
| `required` | `false` lets the value be empty (default `true`) |
| `help` | A hint shown next to the field |

## Settings

`data/settings.yaml` holds values shared by everyone; `data/settings.local.yaml`
holds this machine's values and overrides it. Jobs read them as
`${setting.<name>}`.

| Setting | Used for |
|---|---|
| `max_parallel` | How many jobs of a recipe may run at the same time (default 3) |
| `p4_servers` | Every Perforce server, by name: `port`, `user`, `workspace`. Jobs pick one with `${setting.p4_servers.<name>}` |
| anything else | Whatever your jobs refer to, such as `workspace_root`, `tools_repo`, `probes_dir`, `p4v_path`, `build_console` |

```yaml
p4_servers:
  game:                           # the name jobs use
    port: ssl:perforce-game:1666  # the server address (P4PORT)
    user: your.name               # P4USER
    workspace: your-name-game     # the client workspace to sync into (P4CLIENT)
  engine:
    port: perforce-engine:1666
    user: your.name
    workspace: your-name-engine
```

A field left empty falls back to what `p4 set` shows.

There are no passwords anywhere. p4 uses the login you already have
(`p4 -p <port> -u <user> login`, once per server); git uses your credential
manager or SSH key.

## Placeholders and conditions

**Placeholders** put a value into a job's data or a step's parameters:

| Placeholder | Value |
|---|---|
| `${input.branch}` | An input from the form |
| `${setting.workspace_root}` | A setting |
| `${data.depot}` | A value from the job's `data:` block |
| `${probe.at_label}` | A probe, read from the machine at that moment |
| `${steps.sync.files_changed}` | Something an earlier step in the same job returned |

A value that is only a placeholder keeps its type (a list stays a list, a bool
stays a bool). Inside longer text it becomes text: `//depot/${input.branch}`.

**Conditions** are short true/false lines used by `skip_if`, `when`, `switch`,
`verify` and `wait`:

```
input.online
input.online and input.platform in ["ps5", "xbox"]
input.sync_label != '' and probe.at_label == 0
steps.conflicts.count == 0
probe.exe_found == 0
```

Allowed: names (`input.x`, `setting.x`, `data.x`, `probe.x`, `steps.id.x`),
text in quotes, numbers, `true`/`false`, `== != < > <= >=`, `and or not`, `in`,
brackets and lists. Nothing else: no function calls, no Python. A data file can
never run code.

**Conditional data.** A value in `data:` (or in a step's `with:`) can be:

```yaml
data:
  # plain value with a placeholder
  depot: //depot/${input.branch}

  # switch: pick by the value of a name (default is used when no case matches)
  vs_platform:
    switch: input.platform
    cases: { pc: x64, ps5: PS5, xbox: XSX }
    default: x64

  # when: pick by a condition (else is optional)
  server_arg:
    when: input.online
    then: -online
    else: -offline

  # typed value: a path gets an "Open location" button in the window
  exe: { type: path, value: "${setting.workspace_root}/bin/Game.exe" }

  # lists can hold when/switch items; an item whose when is false is left out
  sync_paths:
    - "${data.depot}/source/..."
    - when: input.online
      then: "${data.depot}/assets/online/..."
```

## Jobs

```yaml
display: Code sync                 # name shown in the window
inputs: [branch, platform, online] # which inputs the form asks for
locks: [p4-game]                   # jobs sharing a lock never run at the same time

probes:                            # name: { type: <probe>, ...its parameters }
  at_label: { type: batch_result, path: "${setting.probes_dir}/p4_at_label.bat", args: [...] }

data:                              # the job's own values
  server: "${setting.p4_servers.game}"
  depot: //depot/${input.branch}

skip_if: probe.at_label == 0       # skip the whole job when true

steps:
  - id: sync                       # name later steps use: ${steps.sync.files_changed}
    action: p4_sync                # a file in actions/
    display: Sync code             # optional label in the steps list
    skip_if: input.offline         # optional: skip this step when true
    on_fail: ask                   # ask (default), stop or continue
    timeout: 600                   # optional, seconds
    with:                          # the action's parameters
      server: "${data.server}"
      paths: ["${data.depot}/..."]
```

**When a step fails**, `on_fail` decides what happens:

| `on_fail` | Effect |
|---|---|
| `ask` (default) | The run pauses and shows **Resume / Skip / Cancel** |
| `stop` | The job fails at once |
| `continue` | The failure is noted and the run goes on |

**States.** A step, job or recipe item is one of: `pending`, `running`,
`waiting` (for you), `ok`, `skipped`, `failed`, `cancelled`, and for jobs in a
recipe, `blocked` (a job it depends on failed or was cancelled).

## Recipes

```yaml
display: Morning setup
items:
  - name: Sync
    job: code_sync

  - name: Generate projects
    job: generate_projects
    depends_on: [Sync]

  - name: Local config            # runs next to Generate projects
    job: patch_local_config
    depends_on: [Sync]
    inputs: { online: true }      # fixed for this item; not shown in the form

  - name: Build game
    job: build_game
    depends_on: [Generate projects]

  - name: Launch
    job: launch_game
    depends_on: [Build game, Local config]
```

| Field | Meaning |
|---|---|
| `name` | The item's name in this recipe; `depends_on` refers to it |
| `job` | The job file to run (without `.yaml`) |
| `depends_on` | Items that must finish first |
| `inputs` | Values fixed for this item. The same job can appear twice with different fixed inputs |

- Items with nothing between them run at the same time, up to `max_parallel`.
  Steps inside one job still run in order.
- A dependency that ended `ok` or `skipped` lets the next item start. One that
  `failed` or was `cancelled` marks everything after it `blocked`; other
  branches carry on.
- The recipe page shows one combined form for the inputs of all its jobs, and
  an include tick box per job.

## Supported actions

Each action is a file in `actions/`; the file name is what you write in
`action:`. What an action returns can be used by later steps as
`${steps.<id>.<name>}`.

### `run_exe`

Runs a program.

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `path` | path | required | The program |
| `args` | list | `[]` | Arguments |
| `cwd` | path | | Working folder |
| `ok_exit_codes` | list | `[0]` | Exit codes that count as success |
| `wait` | bool | `true` | `false` starts it and moves on at once (for launching a game or an editor) |

Returns `exit_code` (when `wait` is true).

```yaml
- id: launch
  action: run_exe
  with:
    path: "${data.exe}"
    args: [-windowed, "${data.server_arg}"]
    wait: false
```

### `run_batch`

Runs a `.bat` or `.cmd` file through `cmd /c`.

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `path` | path | required | The batch file |
| `args` | list | `[]` | Arguments |
| `cwd` | path | | Working folder |
| `env` | dict | `{}` | Extra environment variables |
| `ok_exit_codes` | list | `[0]` | Exit codes that count as success |

Returns `exit_code`.

```yaml
- id: generate
  action: run_batch
  with:
    path: "${setting.workspace_root}/GenerateProjects.bat"
    args: ["${input.platform}"]
    cwd: "${setting.workspace_root}"
    env: { GEN_VERBOSE: "1" }
```

### `build_solution`

Builds a Visual Studio solution through IncrediBuild:
`BuildConsole.exe <solution> /<mode> /cfg="<config>|<platform>" [/prj=<project>]`.

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `build_console` | path | required | Path to `BuildConsole.exe` |
| `solution` | path | required | The `.sln` file |
| `config` | text | required | Configuration, such as `Release` |
| `platform` | text | required | Solution platform, such as `x64` |
| `project` | text | `""` | Build one project only |
| `mode` | text | `build` | `build`, `rebuild` or `clean` |

Returns `exit_code`. Fails on any exit code other than 0.

```yaml
- id: build
  action: build_solution
  with:
    build_console: "${setting.build_console}"
    solution: "${setting.workspace_root}/build/Game.sln"
    config: "${input.config}"
    platform: "${data.vs_platform}"
```

### `p4_sync`

Syncs Perforce paths from one server, to the latest revision or to a label:
`p4 -p <port> -u <user> -c <workspace> sync <path>[@<label>]`.

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `server` | dict | `{}` | `port`, `user`, `workspace`; usually `${setting.p4_servers.<name>}`. Empty fields use your `p4 set` values |
| `paths` | list | required | Depot paths, such as `//depot/main/source/...` |
| `label` | text | `""` | Sync to `<path>@<label>`; empty means latest |

Returns `files_changed`. Each changed file is written to the log.

```yaml
- id: sync
  action: p4_sync
  with:
    server: "${setting.p4_servers.engine}"
    paths: [//engine/main/...]
```

### `p4_check_conflicts`

Lists files that still need resolving (`p4 resolve -n`).

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `server` | dict | `{}` | The same server as the sync |
| `paths` | list | required | Depot paths |

Returns `count` and `files`.

### `git_sync`

Brings a local git clone up to date: `git fetch <remote>`, `git checkout
<branch>`, `git pull --ff-only <remote> <branch>`. Fast-forward only: it never
makes a merge commit, and fails instead when your clone has diverged.

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `repo` | path | required | The local clone |
| `branch` | text | `""` | Branch to switch to; empty stays on the current one |
| `remote` | text | `origin` | The remote to fetch from |

Returns `files_changed` (from `git diff --name-only` between the old and new
commit). Each changed file is written to the log.

```yaml
- id: sync
  action: git_sync
  with:
    repo: "${setting.tools_repo}"
    branch: main
```

### `edit_text_section`

Keeps a marked block inside a text file, so running it twice gives the same
file:

```ini
; >>> toolset: backend >>>
[Backend]
Host=game-backend.local
; <<< toolset: backend <<<
```

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `file` | path | required | The file to edit (created if missing) |
| `section` | text | required | The marker name |
| `content` | text | | The block's text |
| `content_file` | text | | A file in `resources/` to use as the block; placeholders in it are filled in |
| `mode` | text | `replace_section` | `replace_section` (add or replace), `append_once` (add only if missing), `remove_section` |
| `comment` | text | `#` | The comment sign for that file type (`;` for .ini, `//` for C-like files) |

Returns `changed`. Writes a `.bak` copy before the first change and keeps the
file's line endings.

### `verify`

Checks conditions. All true: ok. Any false: the step fails and each `else`
message is logged.

| Parameter | Type | Meaning |
|---|---|---|
| `checks` | list | Items of `that:` (a condition) and `else:` (the message when it is false) |

```yaml
- id: check_exe
  action: verify
  with:
    checks:
      - that: probe.exe_found == 0
        else: "Game exe not found at ${data.exe}. Build it first."
```

### `wait`

Stops for something only you can do, shows a message and buttons, and can
open the tool to do it in.

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `message` | text | required | What you need to do |
| `details` | any | | Extra lines, such as a list of files |
| `open` | path | | A program, file or folder to open (P4V, an editor, a folder) |
| `check` | condition | | True once the problem is gone. **Continue** only moves on when it is true |
| `allow` | list | `[continue, skip]` | Buttons to show: `continue`, `recheck`, `skip`. Cancel is always shown |

| Button | What it does |
|---|---|
| Continue | "I dealt with it." Runs `check` first when there is one, and stays if it is still false |
| Recheck | Runs `check` and updates the message; does not move on |
| Skip | Marks the step skipped and moves on |
| Cancel | Stops the job |

```yaml
- id: fix
  action: wait
  skip_if: steps.conflicts.count == 0
  with:
    message: "${steps.conflicts.count} files need resolving. Resolve them in P4V, then press Continue."
    details: "${steps.conflicts.files}"
    open: "${data.p4v}"
    check: probe.unresolved == 0
    allow: [continue, recheck]
```

## Supported probes

Declared in a job's `probes:` block as `name: { type: <probe>, ...parameters }`
and used as `probe.<name>` in conditions or `${probe.<name>}` in data. A probe
is read fresh every time it is used, so Recheck really rechecks.

| Probe | Parameters | Value |
|---|---|---|
| `file_exists` | `path` | true when the file or folder exists |
| `file_contains` | `path`, `text` | true when the file contains the text |
| `env_set` | `name` | true when the environment variable is set and not empty |
| `env_value` | `name` | the environment variable's value, or `""` |
| `process_running` | `name` (image name, such as `Game.exe`) | true when it is running (`tasklist`) |
| `batch_result` | `path` (a `.bat`), `args`, `cwd` | the batch file's exit code |

`batch_result` is the one to reach for: any check you can write as a batch file
becomes a probe. The batch file ends with `exit /b <n>`, and the job compares
the number. The examples use only this kind; their batch files are in
`examples/resources/probes/`:

| Batch file | Arguments | Exit code |
|---|---|---|
| `p4_at_label.bat` | port, user, workspace, depot path, label | 0 when a sync to the label would change nothing, else 1 |
| `p4_unresolved.bat` | port, user, workspace, depot path | how many files still need resolving |
| `file_exists.bat` | path | 0 when it exists, else 1 |

```yaml
probes:
  unresolved: { type: batch_result, path: "${setting.probes_dir}/p4_unresolved.bat",
                args: ["${data.server.port}", "${data.server.user}", "${data.server.workspace}", "${data.depot}/..."] }
  exe_found:  { type: batch_result, path: "${setting.probes_dir}/file_exists.bat", args: ["${data.exe}"] }
```

```bat
@echo off
rem p4_unresolved.bat: the exit code is how many files still need resolving.
set COUNT=0
for /f %%N in ('p4 -p %1 -u %2 -c %3 resolve -n "%~4" 2^>nul ^| find /c " - "') do set COUNT=%%N
exit /b %COUNT%
```

## The window

- **Home**: every recipe and job with its last result, and any problems found
  in the data files. **Reload data** reads the files again.
- **Job page**: the input form; the job's data, either **Raw** (as in the file)
  or **Resolved** (with the current inputs filled in, updated as you type);
  **Edit** to change the `data:` block and save it (a `.bak` is kept); the
  steps with their state and time; a **Needs you** area for wait steps and
  failures; the log.
- **Recipe page**: one form for all jobs' inputs (showing which jobs use each),
  the jobs as a graph (one box per job, a line per dependency, jobs in the same
  column run side by side), and a log for all jobs or one.
- **Dry run** (job and recipe): lists what each step would do and which would
  be skipped, without running anything.
- Path values get an **Open location** button that opens Explorer with the
  file selected.

## Example walkthroughs

The files in `examples/` are a working set. Each one below is used as-is.

### 1. Sync code, stop if there are conflicts

`examples/data/jobs/code_sync.yaml` syncs a branch from the `game` p4 server,
adds the online assets only when **Online?** is ticked, adds the assets of the
chosen platform, and skips the whole job when you asked for a label you are
already at (the `p4_at_label.bat` probe exits 0).

With Branch `main`, Platform `ps5`, Online? ticked and no label, the
resolved `sync_paths` are:

```
//depot/main/source/...
//depot/main/script/...
//depot/main/build/...
//depot/main/assets/online/...
//depot/main/assets/ps5/...
```

After the sync, `p4_check_conflicts` counts files to resolve. If there are
any, the `fix` step opens P4V and waits. **Recheck** runs
`p4_unresolved.bat` again; **Continue** moves on only once it exits 0.

`engine_sync.yaml` does the same from the `engine` server, and
`tools_sync.yaml` pulls a git clone with `git_sync`. Each locks its own server
(`p4-game`, `p4-engine`, `git-tools`), so the three run at the same time.

### 2. Build and check the result

`examples/data/jobs/build_game.yaml` maps the platform input to the solution's
platform name with a `switch`, builds with IncrediBuild, and verifies the exe
is where it should be:

```yaml
data:
  vs_platform:
    switch: input.platform
    cases: { pc: x64, ps5: PS5, xbox: XSX }
  exe: { type: path, value: "${setting.workspace_root}/bin/${data.vs_platform}/${input.config}/Game.exe" }
```

With Platform `pc`, Configuration `Release` and `workspace_root: D:/work/game`,
the dry run logs:

```
build  would: C:/Program Files (x86)/IncrediBuild/BuildConsole.exe D:/work/game/build/Game.sln /build /cfg=Release|x64
check_exe  would: Verify: probe.exe_found == 0
Build game (dry run): ok
```

### 3. Patch a local config file from a snippet

`examples/data/jobs/patch_local_config.yaml` puts
`examples/resources/online_backend.ini` into `config/local.ini` when Online? is
ticked, and takes it out again when it is not:

```yaml
- id: backend
  action: edit_text_section
  with:
    file: "${data.config_file}"
    section: backend
    content_file: "${data.snippet}"
    comment: ";"
    mode:
      when: input.online
      then: replace_section
      else: remove_section
```

The snippet uses a placeholder, filled in when the step runs:

```ini
[Backend]
Host=game-backend.local
Branch=${input.branch}
```

### 4. Launch with arguments that depend on inputs

`examples/data/jobs/launch_game.yaml` checks the exe exists, then starts it
without waiting. With Online? unticked, the dry run logs:

```
check_exe  would: Verify: probe.exe_found == 0
launch  would: Run D:/work/game/bin/x64/Release/Game.exe -windowed -offline
```

### 5. The whole morning in one recipe

`examples/data/recipes/morning_setup.yaml` runs all of the above:

```
Sync ─────────┬──┬── Generate projects ── Build game ──┬── Launch
Engine sync ──┤  └── Local config ─────────────────────┘
Tools sync ───┘
```

The three syncs run side by side; Generate projects waits for all of them.
Local config needs only Sync, and runs at the same time as Generate projects
and Build game. If the build fails, Launch is `blocked`, and Local config still
finishes.

### 6. Your own job in two minutes

Say you want a button that clears a cache folder and then starts an editor:

```yaml
# data/jobs/fresh_editor.yaml
display: Fresh editor
inputs: [platform]

data:
  cache: { type: path, value: "${setting.workspace_root}/Saved/Cache" }
  editor: { type: path, value: "${setting.workspace_root}/bin/Editor.exe" }

probes:
  editor_running: { type: process_running, name: Editor.exe }

steps:
  - id: close_first
    action: wait
    skip_if: not probe.editor_running
    with:
      message: The editor is open. Close it, then press Continue.
      check: not probe.editor_running

  - id: clear
    action: run_batch
    with:
      path: "${setting.workspace_root}/tools/ClearCache.bat"
      args: ["${data.cache}"]

  - id: start
    action: run_exe
    with:
      path: "${data.editor}"
      args: ["-platform=${input.platform}"]
      wait: false
```

Save it, press **Reload data**, and it is on the Home page.

## Adding an action or a probe

Add one file. The file name is the action's name; the file holds one class.

```python
# actions/copy_file.py
import shutil

from core.action import Action, Param


class CopyFile(Action):
    params = {
        "source": Param("path", required=True),
        "target": Param("path", required=True),
    }

    def describe(self, p):           # one line for the dry run
        return f"Copy {p.source} to {p.target}"

    def run(self, p, ctx):
        shutil.copyfile(p.source, p.target)
        return ctx.ok("copied")
```

- `params` is checked against every job when the tool loads. Parameter kinds:
  `text`, `bool`, `int`, `list`, `dict`, `path`, `condition`, `any`.
- `ctx` gives the action what it may touch: `ctx.run(args, cwd, env)` runs a
  program (output goes to the log, Cancel and the step's timeout are wired in),
  `ctx.process`, `ctx.p4`, `ctx.git`, `ctx.shell`, `ctx.log(line)`, `ctx.check(condition)`,
  `ctx.fill(text)`, `ctx.ok(message, **outputs)`, `ctx.fail(message)`,
  `ctx.skip()`.
- Programs are run through `ctx`, never through `subprocess` directly, so
  Cancel and timeouts work for every action.

A probe is the same, extending `Probe` and implementing `read(self, p, ctx)`,
which returns the value.

## Folder layout

```
toolset.py          start here: opens the window
core/               engine, loader, conditions, placeholders; no UI code
actions/            one file per action
probes/             one file per probe
ports.py            the edge: running programs, p4, git, opening Explorer
ui/                 the Dear PyGui pages
data/               your jobs, recipes, inputs and settings (see its README)
resources/          text files your jobs use (see its README)
examples/           a working data/ and resources/ to copy and adapt
runs/               one folder per run: log.txt and state.yaml
```

The engine runs on its own threads and sends events (step started, log line,
needs you, step finished) on a queue. The window reads the queue every frame
and sends commands back (continue, skip, cancel), so it never freezes during a
long sync, and the engine has no UI code in it.

## License

MIT. See [LICENSE](LICENSE).
