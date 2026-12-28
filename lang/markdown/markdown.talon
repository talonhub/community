code.language: markdown
-

(level | heading | header) one:
    edit.line_start()
    insert("# ")
(level | heading | header) two:
    edit.line_start()
    insert("## ")
(level | heading | header) three:
    edit.line_start()
    insert("### ")
(level | heading | header) four:
    edit.line_start()
    insert("#### ")
(level | heading | header) five:
    edit.line_start()
    insert("##### ")
(level | heading | header) six:
    edit.line_start()
    insert("###### ")

list [one]:
    edit.line_start()
    insert("- ")
list two:
    edit.line_start()
    insert("    - ")
list three:
    edit.line_start()
    insert("        - ")
list four:
    edit.line_start()
    insert("            - ")
list five:
    edit.line_start()
    insert("                - ")
list six:
    edit.line_start()
    insert("                    - ")

{user.language_mode} block: user.insert_snippet("```{language_mode}\n$0\n```")
code block: 
    user.deprecate_command("2026-12-28", "code block", "snip code")
    user.insert_snippet_by_name("codeQuote")

link: user.insert_snippet_by_name("link")
link clip: user.markdown_insert_link(clip.text())
link wrap clip: user.markdown_wrap_selection_with_link(clip.text())
table header <number_small>: user.markdown_insert_table_header(number_small)
