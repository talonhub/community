from dataclasses import dataclass, field

from talon import registry


class TalonList:
    """Information on a Talon list used to represent it graphically in the expansion"""

    __slots__ = ("name", "id_number", "is_in_registry")

    def __init__(self, name: str, number: int):
        self.name = name
        self.id_number = number
        self.is_in_registry = _is_list_defined(self.name)

    def create_children(self, create_children_callback):
        """Lists have no children, so do nothing"""


def _is_list_defined(name: str):
    return name in registry.lists


@dataclass
class SpokenFormChildren:
    """The children of a parent spoken form"""

    lists: list = field(default_factory=list)
    captures: list = field(default_factory=list)

    def is_empty(self):
        return not self.lists and not self.captures


class TalonCapture:
    """Information on a Talon capture used to represent it graphically in the expansion"""

    __slots__ = ("children", "description", "id_number", "rule", "name")

    def __init__(self, name: str, number: int):
        self.name = name
        self.description = _get_capture_description(name)
        self.id_number = number
        self.rule = _get_capture_rule(name)
        self.children = SpokenFormChildren()

    def compute_talon_script_representation(self):
        return f"<{self.name}>"

    def create_children(self, create_children_callback):
        if self.rule:
            self.children = create_children_callback(self.rule)


def _get_capture_description(name):
    if declaration := registry.decls.captures.get(name):
        return declaration.desc
    return None


def _get_capture_rule(name):
    capture_implementations = registry.captures.get(name)
    if not capture_implementations:
        return None
    most_context_specific_implementation = capture_implementations[-1]
    return most_context_specific_implementation.rule.rule


def _do_delimiters_conflict(text: str):
    # the only relevant delimiters are angle brackets and curly braces
    # this checks if the delimiters at the start and end match using that assumption
    a = text[0]
    b = text[-1]
    return (a == "{") != (b == "}")


def _compute_number_to_spoken_form_dictionary(forms):
    return {f.id_number: f for f in forms.values()}


class SpokenFormTree:
    """Represents the children of the input spoken form"""

    def __init__(self, text):
        self._all_lists = {}
        self._all_captures = {}
        self.children = self._compute_spoken_forms(text)
        self.number_to_list = _compute_number_to_spoken_form_dictionary(self._all_lists)
        self.number_to_capture = _compute_number_to_spoken_form_dictionary(
            self._all_captures
        )
        # these were used for the calculations but are not needed after construction
        del self._all_lists
        del self._all_captures

    def _create_spoken_form(
        self,
        text,
        start,
        i,
        create_function,
        forms,
        encountered_at_this_level,
        prior_encountered,
    ):
        """Create the spoken form object at the location. Raises ValueError with invalid delimiters."""
        if start is None:
            raise ValueError(
                f"Encountered closing delimiter {text[i]} with no opening delimiter in {text}!"
            )
        form_text = text[start : i + 1]
        name = form_text[1:-1]
        if _do_delimiters_conflict(form_text):
            raise ValueError(f"Delimiters did not match for {form_text}")
        # avoid redundancy at the current level. There is no point in listing a list or capture as the child of a spoken form multiple times just because it uses them multiple times.
        if form_text in encountered_at_this_level or i - start < 2:
            return
        # reuse values when possible to improve time and memory efficiency
        # this avoids having to recompute the children of a capture every time it is encountered
        # nonetheless, if something encountered before is a child of a spoken form, it needs to be shown as one of its children, so still add it to the list of forms encountered at this level
        form = prior_encountered.get(form_text)
        if form is None:
            form = create_function(name, len(prior_encountered) + 1)
            prior_encountered[form_text] = form
            # do this after updating the prior encounter dictionary so we can compute the numbers correctly for the children
            form.create_children(self._compute_spoken_forms)
        forms.append(form)
        encountered_at_this_level.add(form_text)

    def _compute_spoken_forms(self, text):
        """Identify the lists and captures that are children of the given text."""
        children = SpokenFormChildren()
        encountered_at_this_level = set()

        start = None
        for i, c in enumerate(text):
            if c in ("{", "<"):
                start = i
            elif c == "}":
                self._create_spoken_form(
                    text,
                    start,
                    i,
                    TalonList,
                    children.lists,
                    encountered_at_this_level,
                    self._all_lists,
                )
                start = None
            elif c == ">":
                self._create_spoken_form(
                    text,
                    start,
                    i,
                    TalonCapture,
                    children.captures,
                    encountered_at_this_level,
                    self._all_captures,
                )
                start = None
        return children

    def is_empty(self):
        return self.children.is_empty()
