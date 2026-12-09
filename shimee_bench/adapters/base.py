"""
Adapter interface.

An adapter is the *only* thing that differs between evaluated systems. The harness plays the
role of a user who types into an editor:

  reset()                              start a fresh user profile / empty document
  commit(reading, surface)             the user confirmed `surface` for `reading` (learning event)
  convert(reading, left_context, n)    the user typed `reading`; return up to n candidates, best first

`left_context` is the full text of the editor before the cursor. Systems that read it
(LLM-based IMEs) should truncate it to what they can handle; systems that ignore it
(classic history-learning IMEs) should declare uses_left_context = False.
"""

from typing import Any, Dict, List, Sequence, Tuple


class IMEAdapter:
    name: str = "adapter"
    uses_left_context: bool = True  # harness only sends left_context if True
    learns_from_commit: bool = True  # harness only sends commit events if True
    thread_safe: bool = False  # True => harness may call convert() concurrently

    def reset(self) -> None:
        """Forget everything learned so far (user history, user dictionary, context)."""

    def convert(self, reading: str, left_context: str = "", n_best: int = 5) -> List[str]:
        """Return candidates for a hiragana `reading`, best first. May return fewer than n_best."""
        raise NotImplementedError

    def commit(self, reading: str, surface: str) -> bool:
        """Report a confirmed conversion. Return False if the user could not have selected it."""
        return True

    def commit_batch(self, pairs: Sequence[Tuple[str, str]]) -> int:
        """Commit many pairs in order. Returns the number of failed commits."""
        return sum(0 if self.commit(r, s) else 1 for r, s in pairs)

    def close(self) -> None:
        """Release resources (subprocesses, connections)."""

    def describe(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "uses_left_context": self.uses_left_context,
            "learns_from_commit": self.learns_from_commit,
        }
