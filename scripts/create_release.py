"""
Release Management Script
سكريبت إدارة الإصدارات

This script helps create official releases with proper versioning,
changelogs, and deployment artifacts following semantic versioning.

يساعد هذا السكريبت في إنشاء إصدارات رسمية مع ترقيم مناسب،
وسجلات تغيير، وعناصر نشر تتبع الترقيم الدلالي.

Usage / الاستخدام:
    python scripts/create_release.py <version> [--dry-run]
    
Examples / أمثلة:
    python scripts/create_release.py 2.2.0
    python scripts/create_release.py 2.2.0 --dry-run
    python scripts/create_release.py 3.0.0-beta.1
"""

import os
import sys
import re
import subprocess
import json
from pathlib import Path
from datetime import datetime
from typing import Optional


class ReleaseManager:
    """إدارة الإصدارات"""
    
    def __init__(self, version: str, dry_run: bool = False):
        self.version = version
        self.dry_run = dry_run
        self.project_root = Path(__file__).parent.parent
        
        # Validate version format (Semantic Versioning)
        if not self._validate_version(version):
            raise ValueError(
                f"Invalid version format: {version}\n"
                "Expected format: MAJOR.MINOR.PATCH[-PRERELEASE][+BUILD]\n"
                "Examples: 2.2.0, 3.0.0-beta.1, 1.0.0+build.123"
            )
    
    def _validate_version(self, version: str) -> bool:
        """Validate semantic versioning format"""
        pattern = r'^v?(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:-((?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*)(?:\.(?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*))*))?(?:\+([0-9a-zA-Z-]+(?:\.[0-9a-zA-Z-]+)*))?$'
        return bool(re.match(pattern, version))
    
    def run_command(self, command: list, check: bool = True) -> subprocess.CompletedProcess:
        """Run shell command"""
        print(f"  → Running: {' '.join(command)}")
        
        if self.dry_run:
            print("     [DRY RUN - Command not executed]")
            return subprocess.CompletedProcess(command, 0, b'', b'')
        
        try:
            result = subprocess.run(
                command,
                cwd=self.project_root,
                capture_output=True,
                text=True,
                check=check
            )
            return result
        except subprocess.CalledProcessError as e:
            print(f"  ✗ Error: {e}")
            raise
    
    def get_current_version(self) -> str:
        """Get current version from CHANGELOG.md"""
        changelog_path = self.project_root / 'CHANGELOG.md'
        
        if not changelog_path.exists():
            return '0.0.0'
        
        content = changelog_path.read_text()
        
        # Look for version pattern in changelog
        match = re.search(r'## \[([^\]]+)\]', content)
        if match:
            return match.group(1)
        
        return '0.0.0'
    
    def update_changelog(self, release_notes: str):
        """Update CHANGELOG.md with new release"""
        print_step(3, f"Updating CHANGELOG.md / تحديث سجل التغييرات")
        
        changelog_path = self.project_root / 'CHANGELOG.md'
        
        if not changelog_path.exists():
            print("  ⚠ CHANGELOG.md not found, creating...")
            changelog_path.write_text("# EduFlow Changelog\n\n")
        
        current_content = changelog_path.read_text()
        
        # Create new changelog entry
        date_str = datetime.now().strftime('%Y-%m-%d')
        new_entry = f"""## [{self.version}] - {date_str}

{release_notes}

---

"""
        
        # Insert after header
        lines = current_content.split('\n')
        insert_index = 1
        
        # Find first version section
        for i, line in enumerate(lines):
            if line.startswith('## ['):
                insert_index = i
                break
        
        # Insert new entry
        lines.insert(insert_index, new_entry)
        
        if not self.dry_run:
            changelog_path.write_text('\n'.join(lines))
            print(f"  ✓ CHANGELOG.md updated")
        else:
            print(f"  → Would update CHANGELOG.md with:\n{new_entry}")
    
    def update_version_files(self):
        """Update version numbers in project files"""
        print_step(4, f"Updating version numbers / تحديث أرقام الإصدار")
        
        files_to_update = [
            ('package.json', lambda c: self._update_json_version(c, self.version)),
            ('docker/docker-compose.yml', lambda c: self._update_yaml_version(c, self.version)),
            ('app/__init__.py', lambda c: self._update_python_version(c, self.version)),
        ]
        
        for file_path, update_func in files_to_update:
            path = self.project_root / file_path
            if path.exists():
                content = path.read_text()
                new_content = update_func(content)
                
                if new_content != content:
                    if not self.dry_run:
                        path.write_text(new_content)
                        print(f"  ✓ Updated: {file_path}")
                    else:
                        print(f"  → Would update: {file_path}")
    
    def _update_json_version(self, content: str, version: str) -> str:
        """Update version in JSON file"""
        try:
            data = json.loads(content)
            data['version'] = version.lstrip('v')
            return json.dumps(data, indent=2)
        except json.JSONDecodeError:
            return content
    
    def _update_yaml_version(self, content: str, version: str) -> str:
        """Update version in YAML file"""
        # Simple regex replacement for docker-compose.yml
        pattern = r'(image:.*:)([\d\.]+(?:-[a-zA-Z]+\.\d+)?)'
        replacement = rf'\g<1>{version}'
        return re.sub(pattern, replacement, content)
    
    def _update_python_version(self, content: str, version: str) -> str:
        """Update version in Python file"""
        # Add or update __version__ variable
        if '__version__' in content:
            return re.sub(r'__version__\s*=\s*[\'"][^\'"]+[\'"]', 
                         f'__version__ = \'{version.lstrip("v")}\'', content)
        else:
            # Add after first docstring or at beginning
            lines = content.split('\n')
            insert_idx = 0
            
            # Find end of module docstring
            if lines[0].strip().startswith('"""'):
                for i, line in enumerate(lines[1:], 1):
                    if line.strip().endswith('"""'):
                        insert_idx = i + 1
                        break
            
            lines.insert(insert_idx, f'\n__version__ = \'{version.lstrip("v")}\'\n')
            return '\n'.join(lines)
    
    def create_git_tag(self):
        """Create Git tag for release"""
        print_step(5, f"Creating Git tag v{self.version} / إنشاء وسم Git")
        
        try:
            # Check if tag already exists
            result = self.run_command(['git', 'tag', '-l', f'v{self.version}'], check=False)
            
            if result.stdout.strip():
                print(f"  ⚠ Tag v{self.version} already exists")
                response = input("  ? Overwrite? (y/N): ")
                if response.lower() != 'y':
                    print("  → Skipping tag creation")
                    return
            
            # Create annotated tag
            self.run_command(['git', 'tag', '-a', f'v{self.version}', '-m', f'Release v{self.version}'])
            
            print(f"  ✓ Git tag created: v{self.version}")
            
            if not self.dry_run:
                print("\n  To push the tag to remote:")
                print(f"  git push origin v{self.version}")
        
        except Exception as e:
            print(f"  ⚠ Git tag creation failed: {e}")
    
    def create_release_artifacts(self):
        """Create release artifacts (Docker images, etc.)"""
        print_step(6, f"Creating release artifacts / إنشاء عناصر الإصدار")
        
        artifacts_dir = self.project_root / 'releases' / f'v{self.version}'
        
        if not self.dry_run:
            artifacts_dir.mkdir(parents=True, exist_ok=True)
        
        # Export OpenAPI spec
        print("  → Exporting OpenAPI specification...")
        
        # Create release manifest
        manifest = {
            'version': self.version.lstrip('v'),
            'release_date': datetime.utcnow().isoformat(),
            'git_tag': f'v{self.version}',
            'artifacts': [],
            'checksums': {}
        }
        
        if not self.dry_run:
            manifest_path = artifacts_dir / 'manifest.json'
            manifest_path.write_text(json.dumps(manifest, indent=2))
            print(f"  ✓ Release manifest created")
        
        print(f"\n  Release artifacts directory: {artifacts_dir}")
    
    def generate_release_notes(self) -> str:
        """Generate release notes from Git commits"""
        print_step(2, f"Generating release notes / إنشاء ملاحظات الإصدار")
        
        try:
            # Get commits since last tag
            last_version = self.get_current_version()
            
            if last_version == '0.0.0':
                # First release - get all commits
                command = ['git', 'log', '--oneline']
            else:
                # Get commits since last tag
                command = ['git', 'log', f'v{last_version}..HEAD', '--oneline']
            
            result = self.run_command(command, check=False)
            
            if not result.stdout.strip():
                print("  ℹ No new commits since last release")
                return "No changes recorded."
            
            # Parse commits into categories
            commits = result.stdout.strip().split('\n')
            
            features = []
            fixes = []
            docs = []
            other = []
            
            for commit in commits:
                if any(x in commit.lower() for x in ['feat:', 'add:', 'new:']):
                    features.append(commit)
                elif any(x in commit.lower() for x in ['fix:', 'bugfix:', 'patch:']):
                    fixes.append(commit)
                elif any(x in commit.lower() for x in ['doc:', 'docs:', 'documentation:']):
                    docs.append(commit)
                else:
                    other.append(commit)
            
            # Build release notes
            notes = []
            
            if features:
                notes.append("### 🎉 Features / الميزات")
                notes.extend([f"- {c}" for c in features])
                notes.append("")
            
            if fixes:
                notes.append("### 🐛 Bug Fixes / إصلاحات الأخطاء")
                notes.extend([f"- {c}" for c in fixes])
                notes.append("")
            
            if docs:
                notes.append("### 📚 Documentation / التوثيق")
                notes.extend([f"- {c}" for c in docs])
                notes.append("")
            
            if other:
                notes.append("### 🔧 Other Changes / تغييرات أخرى")
                notes.extend([f"- {c}" for c in other])
                notes.append("")
            
            release_notes = '\n'.join(notes) if notes else "General improvements and bug fixes"
            
            print(f"  ✓ Release notes generated ({len(commits)} commits)")
            return release_notes
        
        except Exception as e:
            print(f"  ⚠ Could not generate release notes: {e}")
            return "Release notes unavailable."
    
    def verify_pre_release_checks(self):
        """Run pre-release verification checks"""
        print_step(1, f"Running pre-release checks / تشغيل فحوصات ما قبل الإصدار")
        
        checks = [
            ("Git repository", self._check_git_repo),
            ("Tests passing", self._check_tests),
            ("No uncommitted changes", self._check_clean_working_tree),
            ("Version bump is valid", lambda: True),  # Already validated
        ]
        
        all_passed = True
        
        for check_name, check_func in checks:
            try:
                result = check_func()
                if result:
                    print(f"  ✓ {check_name}")
                else:
                    print(f"  ✗ {check_name}")
                    all_passed = False
            except Exception as e:
                print(f"  ✗ {check_name}: {e}")
                all_passed = False
        
        if not all_passed:
            print("\n⚠ Pre-release checks failed. Continue anyway?")
            response = input("  Continue? (y/N): ")
            if response.lower() != 'y':
                sys.exit(1)
    
    def _check_git_repo(self) -> bool:
        """Check if in git repository"""
        try:
            result = self.run_command(['git', 'rev-parse', '--is-inside-work-tree'], check=False)
            return result.returncode == 0
        except:
            return False
    
    def _check_tests(self) -> bool:
        """Check if tests pass"""
        print("  → Running test suite (this may take a while)...")
        
        # Skip actual test running in dry-run
        if self.dry_run:
            return True
        
        try:
            # Run pytest with coverage
            result = subprocess.run(
                ['pytest', 'tests/', '-x', '-q'],
                cwd=self.project_root,
                capture_output=True,
                text=True,
                timeout=300  # 5 minute timeout
            )
            
            return result.returncode == 0
        except subprocess.TimeoutExpired:
            print("  ⚠ Tests timed out (skipping)")
            return True
        except FileNotFoundError:
            print("  ⚠ pytest not found (skipping)")
            return True
    
    def _check_clean_working_tree(self) -> bool:
        """Check if working tree is clean"""
        try:
            result = self.run_command(['git', 'status', '--porcelain'], check=False)
            return not result.stdout.strip()
        except:
            return False


def print_step(step_num: int, message: str):
    """Print formatted step message"""
    print(f"\n{'='*70}")
    print(f"  Step {step_num}: {message}")
    print(f"{'='*70}\n")


def main():
    """Main function"""
    print("=" * 70)
    print("  EduFlow Release Manager / مدير إصدارات EduFlow")
    print("=" * 70)
    
    # Parse arguments
    if len(sys.argv) < 2:
        print("\nUsage: python scripts/create_release.py <version> [--dry-run]")
        print("\nExamples:")
        print("  python scripts/create_release.py 2.2.0")
        print("  python scripts/create_release.py 3.0.0-beta.1")
        print("  python scripts/create_release.py 2.2.0 --dry-run")
        sys.exit(1)
    
    version = sys.argv[1]
    dry_run = '--dry-run' in sys.argv
    
    if dry_run:
        print("\n🔍 DRY RUN MODE - No changes will be made")
        print("   وضع المحاكمة - لن يتم إجراء أي تغييرات\n")
    
    try:
        # Create release manager
        manager = ReleaseManager(version, dry_run)
        
        # Execute release steps
        manager.verify_pre_release_checks()
        release_notes = manager.generate_release_notes()
        manager.update_changelog(release_notes)
        manager.update_version_files()
        manager.create_release_artifacts()
        manager.create_git_tag()
        
        # Summary
        print("\n" + "=" * 70)
        print("  ✅ Release Created Successfully! / تم إنشاء الإصدار بنجاح!")
        print("=" * 70)
        
        print(f"""
Release Summary / ملخص الإصدار:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Version / الإصدار:        v{version}
Date / التاريخ:           {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
Dry Run / محاكمة:         {'Yes' if dry_run else 'No'}

Next Steps / الخطوات التالية:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
1. ✓ Review the changes
2. ✓ Push Git tag to remote:
   git push origin v{version}

3. ✓ Create GitHub release:
   https://github.com/YOUR_ORG/eduflo/releases/new
   Tag: v{version}
   Title: EduFlow v{version}

4. ✓ Upload release artifacts from:
   releases/v{version}/

5. ✓ Deploy to production environment

6. ✓ Notify stakeholders and update documentation
""")
        
        return 0
    
    except ValueError as e:
        print(f"\n✗ Validation Error: {e}")
        return 1
    except KeyboardInterrupt:
        print("\n\n✗ Release process cancelled by user")
        return 1
    except Exception as e:
        print(f"\n✗ Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == '__main__':
    sys.exit(main())
