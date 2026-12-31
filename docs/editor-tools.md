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
