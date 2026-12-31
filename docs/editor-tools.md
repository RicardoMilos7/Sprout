# Editor tool command protocol

`sprout_editor` provides the headless boundary for editor tools. The host can
capture a scene and selection with `prepare_tool`, then send that request to an
explicitly selected native tool using `run_editor_tool` on a worker.
Apply its response with `apply_tool_reply` and the original request.

The tool receives one UTF-8 JSON request on standard input and writes one
UTF-8 `EditorToolReply` to standard output. Echo its protocol, action, revision
and digest. For example, an edit can contain the command `rename_entity` and
`params_json` equal to `{"id":"0000000000000001","name":"West corner"}`.
The command names and parameters are the same as the headless scene API.

The host runs the child with bounded output and a deadline. An error, stale
revision, wrong scene or invalid command publishes nothing. A successful
response applies all edits as a single **Undo**. The protocol cannot save
files or run commands on the operating system. The native tool itself runs
with your OS permissions, so select only trusted programs; this is crash
isolation, not an operating-system sandbox.

In Studio, open **World → Plugins → Editor tool**, enter the exact absolute
path to a trusted tool and the action name, then choose **Run and preview
edits**. Review the proposed commands before choosing **Apply edits**.
You can discard the proposal without changing the scene. The same boundary
is available to custom hosts; it does not yet discover Studio panels,
viewport tools or inspector editors automatically.

## Author an ordinary custom panel

The version-two panel protocol adds a bounded value-only form to the same
trusted tool workflow. Studio renders the controls with Radish; the child
never receives a live widget, filesystem handle, project path, or editor
authority. Existing version-one tools and their command JSON are unchanged.

Try the included [region panel](../editor/examples/region_panel.ct). From
the root of this repository, build it as a native executable at an absolute
path you control:

```sh
carrot build editor --example region_panel --release --locked --offline -j1 -o /absolute/path/region_panel
```

On Windows choose a native executable filename ending in `.exe`. Open a
project in Studio, select one or more entities, then open **World → Plugins →
Editor tool**. Enter the executable's exact absolute path and action
`region.open`, and choose **Open custom panel**. Edit the region name and
district number, choose North or South, or toggle the geographical prefix.
**Preview region name** invokes the declared action on the same trusted
program. The proposed ordinary scene commands appear before **Apply panel
edits**. Apply publishes one undoable edit batch; Discard publishes nothing.
The example renames the selected entities; it does not save files or mutate
a viewport directly.

To change a panel's code, rebuild the executable at the trusted path and
choose **Reload panel**. Studio captures a fresh scene and opens the new
definition. Compatible, valid drafts with unchanged stable field IDs are
preserved; removed fields, changed control types, or invalidated constraints
use the new defaults. Reload is explicit: observing an executable change
never starts a process automatically. A crash, timeout, malformed reply,
or stale response cannot change the scene or replace a panel from a
different invocation.

### Protocol 2

A child accepts one UTF-8 `EditorPanelRequest` on standard input and writes
one UTF-8 `EditorPanelReply` to standard output. The outer protocol is
`EDITOR_PANEL_PROTOCOL` (2). The nested `scene` value is the ordinary
version-one request/reply; echo its action, revision and digest unchanged.
On entry the outer `panel` is absent and `values` is empty. On a declared
button action, Studio supplies the current panel ID and one typed value per
interactive field in schema order. Read-only text is not an input.
A program can query an input with `request.value("name")` and return a
fresh definition with its reply.

```carrot
use sprout_editor.{EditorPanel, EditorPanelAction, EditorPanelControl, EditorPanelField}

fn panel(): EditorPanel {
    EditorPanel {
        id: "region".to_string(),
        title: "Region editor".to_string(),
        description: "Edit the selected region.".to_string(),
        fields: [
            EditorPanelField {
                id: "name".to_string(),
                label: "Region name".to_string(),
                control: EditorPanelControl.Text {
                    value: "Valley".to_string(),
                    maximum: 64,
                },
            },
        ].to_list(),
        actions: [
            EditorPanelAction {
                id: "region.rename".to_string(),
                label: "Preview rename".to_string(),
            },
        ].to_list(),
    }
}
```

Controls are read-only text, bounded single-line text, whole numbers with
inclusive minimum and maximum, a toggle, and a bounded set of named choices.
Panels have at most 32 fields, 16 actions and 16 choices per field; stable
keys are unique short ASCII identifiers. Text inputs are limited to at most
1,024 UTF-8 bytes and labels/descriptions have smaller independent display
budgets. The host checks a complete schema before drawing it and checks
the typed draft inputs before executing an action. Invalid, duplicate,
missing or unexpected fields fail closed.

The same headless APIs are available to custom hosts:
`prepare_editor_panel`, `run_editor_panel`, `preview_editor_panel`,
and `apply_editor_panel`. The process uses the existing 16 MiB request,
128 KiB stdout and bounded stderr limits, an isolated working directory,
and a short deadline (3 seconds by default). Preview dry-runs scene commands
against the captured snapshot. Apply checks the original receipt and current
revision again, so stale previews cannot silently edit a newer scene.

This is an ordinary hosted custom panel and command-authoring capability, not
an in-process arbitrary Radish plugin. Automatic panel discovery, arbitrary
widget code, custom viewport input tools, and automatic Inspector editor
registration still require their own extension contracts. Run only native
tool executables you trust, as in protocol 1.
