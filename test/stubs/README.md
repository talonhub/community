This directory contains stubs of Talon APIs for use in tests. It is made available by pytest's pythonpath configuration, see pyproject.toml.

The implementation of the stubs will mostly be noops, but some functionality (e.g. actions) are needed by tests and so are implemented to allow for easy introspection and changing.

## Actions

Importing the file defining an action lets you use the action in a test file. To prevent the pre-commit from removing an unreferenced import, end the line with: `# noqa: F401`.

Unreferenced Import Example:

```python
import lang.tags.functions  # noqa: F401
```

You can use the `actions.register_test_action` method to override an action.

Example:

```python
actions.register_test_action("user", "add_phrase_to_history", lambda x: None)
```

The arguments in order are: the action namespace, the action name, and the replacement function.
