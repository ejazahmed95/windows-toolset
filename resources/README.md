# resources/

Text files your jobs use, such as a snippet that `edit_text_section` puts
into a config file with `content_file: <name>`. Placeholders like
`${input.branch}` inside them are filled in when the step runs.

Everything in this folder except this README is ignored by git. Start from
`examples/resources/`.
