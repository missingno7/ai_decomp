"""What the search needs from a project. The only thing that search/ and compile/ both know."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Result:
    score: float                                                       # 0: exact, as far as the search can see
    key: object                                                        # equal for versions with equal compiled code
    bytes: int = 0                                                     # differing bytes, for the reader only


class Problem:
    step = 60                                                          # versions that one compiler run takes comfortably

    def evaluate(self, texts):
        """{text: Result}. A version that does not compile or is refused is left out."""
        raise NotImplementedError

    def settle(self, texts):
        """{text: Result} of the same versions without any shortcut that evaluate takes. The search asks for its best ones."""
        return {}

    def explain(self, texts):
        """What none of these versions reached, for whoever writes the next template. The best version comes first."""
        return ''

    def refusal(self, text):
        """Why evaluate left this version out, for the reader."""
        return ''

    def confirm(self, text):
        """None when the version holds in the real source file with every neighbour unchanged, else the reason."""
        raise NotImplementedError
