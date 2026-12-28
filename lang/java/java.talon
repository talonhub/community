code.language: java
-

tag(): user.code_imperative
tag(): user.code_object_oriented

tag(): user.code_comment_line
tag(): user.code_comment_block_c_like
tag(): user.code_data_bool
tag(): user.code_data_null
tag(): user.code_functions
tag(): user.code_libraries
tag(): user.code_operators_array
tag(): user.code_operators_assignment
tag(): user.code_operators_bitwise
tag(): user.code_operators_lambda
tag(): user.code_operators_math
tag(): user.code_keywords

settings():
    user.code_private_function_formatter = "PRIVATE_CAMEL_CASE"
    user.code_protected_function_formatter = "PRIVATE_CAMEL_CASE"
    user.code_public_function_formatter = "PRIVATE_CAMEL_CASE"
    user.code_private_variable_formatter = "PRIVATE_CAMEL_CASE"
    user.code_protected_variable_formatter = "PRIVATE_CAMEL_CASE"
    user.code_public_variable_formatter = "PRIVATE_CAMEL_CASE"

state var:
    user.deprecate_command("2026-11-13", "state var", "put var")
    insert("var ")

# Types Commands
boxed [type] {user.java_boxed_type}: insert(user.java_boxed_type + " ")

generic [type] {user.java_generic_data_structure}:
    user.insert_between(java_generic_data_structure + "<", ">")

#This is not part of the long term stable API
#After we implement generics support for several languages,
# we plan on abstracting out from the specific implementations into a general grammar
#Usage:
# built in types: "list of string" -> List<String>
# user type with the type prefix: "type user type of string" -> UserType<String>
# multiple type parameters: "map of string and integer" -> Map<String, Integer>
# user type as a parameter does not require the type prefix: "list of user type" -> List<UserType>
# generic types can be nested. Example: "list of list of string" -> List<List<String>>
# a nested generic type can be exited with "done". Example: "map of list of integer done string" -> Map<List<Integer>, String>
<user.java_generic_type>: insert(java_generic_type + " ")

# Arrays
type {user.code_type} array:
    insert(user.code_type)
    user.code_operator("SUBSCRIPT")

state {user.java_modifier}:
    user.deprecate_command("2026-12-07", "state {{user.java_modifier}}", "[put] {{user.code_keyword_unprefixed}}+")
    insert(user.java_modifier + " ")

op array: user.code_operator("SUBSCRIPT")

op new: insert("new ")
