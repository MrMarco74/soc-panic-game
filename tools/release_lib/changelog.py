"""
Changelog Management for SOC-PANIC Digital
"""

import json
from typing import Dict, List, Optional


class ChangelogManager:
    """Manage changelog creation and formatting"""

    SECTION_EMOJIS = {
        'features': '🚀 New Features',
        'improvements': '⚡ Improvements',
        'fixes': '🐛 Bug Fixes',
        'security': '🔒 Security',
    }

    def __init__(self):
        self.changelog_data: Optional[Dict] = None

    def collect_interactive(self, version: str) -> Dict:
        print(f"\n--- Changelog for v{version} ---")
        title = input("Release title: ").strip() or f"Release {version}"
        
        sections = []
        for key, name in self.SECTION_EMOJIS.items():
            print(f"\nItems for {name} (empty line when done):")
            items = []
            while True:
                item = input("  • ").strip()
                if not item:
                    break
                items.append(item)
            
            if items:
                sections.append({'key': key, 'name': name, 'items': items})

        self.changelog_data = {
            'version': version,
            'title': title,
            'sections': sections
        }
        return self.changelog_data

    def preview_changelog(self, data: Dict):
        print(f"\n--- Preview: {data['title']} (v{data['version']}) ---")
        for section in data['sections']:
            print(f"\n{section['name']}")
            for item in section['items']:
                print(f"  • {item}")
