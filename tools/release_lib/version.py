"""
Semantic Version Management for SOC-PANIC Digital
"""

import re
from typing import Tuple


class SemanticVersion:
    """Parse and manipulate semantic versions"""

    def __init__(self, version_string: str):
        """
        Initialize a semantic version from a string.

        Args:
            version_string: Version in format "MAJOR.MINOR.PATCH" (e.g., "1.0.0")
        """
        match = re.match(r'^(\d+)\.(\d+)\.(\d+)$', version_string.strip())
        if not match:
            raise ValueError(
                f"Invalid version format: '{version_string}'. "
                f"Expected format: MAJOR.MINOR.PATCH (e.g., 1.0.0)"
            )

        self.major, self.minor, self.patch = map(int, match.groups())
        self.original = version_string.strip()

    def bump(self, bump_type: str) -> str:
        """
        Bump version according to type.
        """
        bump_type = bump_type.lower()

        if bump_type == 'major':
            return f"{self.major + 1}.0.0"
        elif bump_type == 'minor':
            return f"{self.major}.{self.minor + 1}.0"
        elif bump_type == 'patch':
            return f"{self.major}.{self.minor}.{self.patch + 1}"
        else:
            raise ValueError(
                f"Invalid bump type: '{bump_type}'. "
                f"Expected one of: 'major', 'minor', 'patch'"
            )

    def compare(self, other: 'SemanticVersion') -> int:
        self_tuple = (self.major, self.minor, self.patch)
        other_tuple = (other.major, other.minor, other.patch)

        if self_tuple < other_tuple:
            return -1
        elif self_tuple > other_tuple:
            return 1
        else:
            return 0

    def __str__(self) -> str:
        return f"{self.major}.{self.minor}.{self.patch}"

    def __repr__(self) -> str:
        return f"SemanticVersion('{self}')"


def extract_version_from_file(file_path: str) -> SemanticVersion:
    """
    Extract version from main.py.
    """
    with open(file_path, 'r') as f:
        content = f.read()

    # Look for version="X.Y.Z" pattern in FastAPI definition
    match = re.search(r'version\s*=\s*["\'](\d+\.\d+\.\d+)["\']', content)
    if not match:
        raise ValueError(f"Could not find version string in {file_path}")

    return SemanticVersion(match.group(1))
