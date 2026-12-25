#!/usr/bin/env python3
"""
Validate plugin links and paths.

This script validates:
- Screenshot URLs are valid and reachable
- Repository URLs are valid and reachable
- Plugin paths exist in the repository (for monorepo plugins)
- Plugin id is present, in camelCase format, and matches the repository's plugin.json
- Plugin name matches the name in the repository's plugin.json file
"""

import json
import os
import re
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

import requests

from apps import PLUGIN_DIRS

# GitHub token for authenticated API requests (avoids rate limiting)
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN")

# Retry configuration
MAX_RETRIES = 3

# ANSI color codes for output
GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
RESET = "\033[0m"

GITHUB_HOSTS = {"github.com", "raw.githubusercontent.com", "api.github.com"}


def get_github_headers() -> dict:
    """Return authorization headers for GitHub requests."""
    if GITHUB_TOKEN:
        return {"Authorization": f"token {GITHUB_TOKEN}"}
    return {}


def is_github_url(url: str) -> bool:
    """Check if a URL is hosted on GitHub."""
    return urlparse(url).netloc in GITHUB_HOSTS


def request_with_retry(method: str, url: str, **kwargs) -> requests.Response:
    """
    Make an HTTP request with retry + exponential backoff for 4xx errors.
    """
    last_response = None
    for attempt in range(MAX_RETRIES + 1):
        response = getattr(requests, method)(url, **kwargs)
        if response.status_code < 400 or response.status_code >= 500:
            return response
        last_response = response
        if attempt < MAX_RETRIES:
            wait = 2 ** attempt
            print(f"\n  Retry {attempt + 1}/{MAX_RETRIES} for {url} "
                  f"(HTTP {response.status_code}), waiting {wait}s...", end="")
            time.sleep(wait)
    return last_response


def is_camel_case(s: str) -> bool:
    """
    Check if a string is in camelCase format.

    camelCase rules:
    - Starts with a lowercase letter
    - Contains only letters and digits (no underscores, hyphens, or spaces)
    - May have uppercase letters in the middle (but not at the start)

    Returns:
        True if the string is in camelCase format
    """
    if not s:
        return False
    # Must start with lowercase letter, contain only alphanumeric characters
    # and have at least one character
    return bool(re.match(r'^[a-z][a-zA-Z0-9]*$', s))


def validate_url(url: str, timeout: int = 10) -> tuple[bool, str]:
    """
    Validate that a URL is reachable.

    Returns:
        (is_valid, error_message)
    """
    try:
        headers = get_github_headers() if is_github_url(url) else {}
        response = request_with_retry("head", url, timeout=timeout, allow_redirects=True, headers=headers)
        if response.status_code == 405:  # HEAD not allowed, try GET
            response = request_with_retry("get", url, timeout=timeout, stream=True, allow_redirects=True, headers=headers)

        if response.status_code >= 200 and response.status_code < 400:
            return True, ""
        else:
            return False, f"HTTP {response.status_code}"
    except requests.exceptions.Timeout:
        return False, "Request timeout"
    except requests.exceptions.ConnectionError:
        return False, "Connection error"
    except requests.exceptions.RequestException as e:
        return False, str(e)


def validate_repo_path(repo_url: str, path: str) -> tuple[bool, str]:
    """
    Validate that a path exists in a git repository.
    Supports GitHub, GitLab, Codeberg, Tangled, and other common git hosting services.

    Returns:
        (is_valid, error_message)
    """
    parsed = urlparse(repo_url)

    # Extract owner/repo from path like /owner/repo or /owner/repo.git
    repo_path = parsed.path.strip("/")
    if repo_path.endswith(".git"):
        repo_path = repo_path[:-4]
    path_parts = repo_path.split("/")
    if len(path_parts) < 2:
        return False, "Invalid repository URL format"

    owner, repo = path_parts[0], path_parts[1]

    # Determine hosting service and construct API URL
    api_url = None
    service_name = None

    if parsed.netloc == "github.com":
        # GitHub API
        api_url = f"https://api.github.com/repos/{owner}/{repo}/contents/{path}"
        service_name = "GitHub"
    elif parsed.netloc == "gitlab.com" or "gitlab" in parsed.netloc:
        # GitLab API (gitlab.com or self-hosted)
        # URL encode the project path (owner/repo)
        project_path = f"{owner}%2F{repo}"
        base_url = f"https://{parsed.netloc}"
        api_url = f"{base_url}/api/v4/projects/{project_path}/repository/tree?path={path}"
        service_name = "GitLab"
    elif parsed.netloc == "codeberg.org" or "gitea" in parsed.netloc or "forgejo" in parsed.netloc:
        # Codeberg/Gitea/Forgejo API
        base_url = f"https://{parsed.netloc}"
        api_url = f"{base_url}/api/v1/repos/{owner}/{repo}/contents/{path}"
        service_name = "Gitea/Forgejo"
    elif parsed.netloc == "tangled.org":
        api_url = f"https://tangled.org/{owner}/{repo}/tree/HEAD/{path}"
        service_name = "Tangled"
    else:
        # Unknown hosting service - skip path validation with warning
        return True, f"Warning: Path validation skipped for {parsed.netloc} (unsupported hosting service)"

    try:
        headers = {}
        if service_name == "GitHub" and GITHUB_TOKEN:
            headers["Authorization"] = f"token {GITHUB_TOKEN}"

        response = request_with_retry("get", api_url, timeout=10, headers=headers)
        if response.status_code == 200:
            # For GitLab, check if the response is an empty array (path not found)
            if service_name == "GitLab":
                data = response.json()
                if isinstance(data, list) and len(data) == 0:
                    return False, f"Path '{path}' not found in repository"
            return True, ""
        elif response.status_code == 404:
            return False, f"Path '{path}' not found in repository"
        else:
            return False, f"{service_name} API returned HTTP {response.status_code}"
    except requests.exceptions.RequestException as e:
        return False, f"Failed to check path: {str(e)}"


def fetch_plugin_json(repo_url: str, path: str = "") -> tuple[dict | None, str]:
    """
    Fetch the plugin.json file from a git repository.

    Args:
        repo_url: The repository URL
        path: Optional path for monorepo plugins (if specified, fetches from {repo}/{path}/plugin.json)

    Returns:
        (plugin_data, error_message) - plugin_data is None if failed
    """
    parsed = urlparse(repo_url)

    # Extract owner/repo from path like /owner/repo or /owner/repo.git
    repo_path = parsed.path.strip("/")
    if repo_path.endswith(".git"):
        repo_path = repo_path[:-4]
    path_parts = repo_path.split("/")
    if len(path_parts) < 2:
        return None, "Invalid repository URL format"

    owner, repo = path_parts[0], path_parts[1]

    # Construct the path to plugin.json
    plugin_json_path = f"{path}/plugin.json" if path else "plugin.json"

    # Try different methods to fetch the file
    raw_url = None

    if parsed.netloc == "github.com":
        headers = {}
        if GITHUB_TOKEN:
            headers["Authorization"] = f"token {GITHUB_TOKEN}"

        # Try common default branch names
        for branch in ["main", "master"]:
            raw_url = f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/{plugin_json_path}"
            try:
                response = request_with_retry("get", raw_url, timeout=10, headers=headers)
                if response.status_code == 200:
                    try:
                        return response.json(), ""
                    except json.JSONDecodeError as e:
                        return None, f"Invalid JSON in plugin.json: {e}"
            except requests.exceptions.RequestException:
                continue
        return None, f"plugin.json not found at {plugin_json_path}"
    elif parsed.netloc == "gitlab.com" or "gitlab" in parsed.netloc:
        # GitLab raw file URL
        project_path = f"{owner}/{repo}"
        raw_url = f"https://{parsed.netloc}/{project_path}/-/raw/HEAD/{plugin_json_path}"
    elif parsed.netloc == "codeberg.org" or "gitea" in parsed.netloc or "forgejo" in parsed.netloc:
        # Gitea/Forgejo raw file URL
        raw_url = f"https://{parsed.netloc}/{owner}/{repo}/raw/branch/HEAD/{plugin_json_path}"
    elif parsed.netloc == "tangled.org":
        # Tangled raw file URL (HEAD follows the repository's default branch)
        raw_url = f"https://tangled.org/{owner}/{repo}/raw/HEAD/{plugin_json_path}"
    else:
        return None, f"Unsupported hosting service: {parsed.netloc}"

    try:
        response = request_with_retry("get", raw_url, timeout=10)
        if response.status_code == 200:
            try:
                plugin_data = response.json()
                return plugin_data, ""
            except json.JSONDecodeError as e:
                return None, f"Invalid JSON in plugin.json: {e}"
        elif response.status_code == 404:
            return None, f"plugin.json not found at {plugin_json_path}"
        else:
            return None, f"Failed to fetch plugin.json: HTTP {response.status_code}"
    except requests.exceptions.RequestException as e:
        return None, f"Failed to fetch plugin.json: {str(e)}"


def validate_plugin(plugin_file: Path) -> list[str]:
    """
    Validate a single plugin file.

    Returns:
        List of error messages (empty if valid)
    """
    errors = []

    try:
        with open(plugin_file, "r") as f:
            plugin = json.load(f)
    except json.JSONDecodeError as e:
        return [f"Invalid JSON: {e}"]
    except Exception as e:
        return [f"Failed to read file: {e}"]

    plugin_name = plugin.get("name", plugin_file.stem)

    # Validate id field
    if "id" not in plugin:
        errors.append("Missing required 'id' property")
    else:
        plugin_id = plugin["id"]
        if not plugin_id:
            errors.append("ID is empty")
        elif not is_camel_case(plugin_id):
            errors.append(f"ID '{plugin_id}' is not in camelCase format (must start with lowercase letter and contain only letters/digits)")

    # Validate screenshot
    if "screenshot" not in plugin:
        errors.append("Missing required 'screenshot' property")
    else:
        screenshot_url = plugin["screenshot"]
        if not screenshot_url:
            errors.append("Screenshot URL is empty")
        else:
            is_valid, error_msg = validate_url(screenshot_url)
            if not is_valid:
                errors.append(f"Screenshot URL unreachable: {error_msg}")

    # Validate repo
    if "repo" not in plugin:
        errors.append("Missing required 'repo' property")
    else:
        repo_url = plugin["repo"]
        if not repo_url:
            errors.append("Repository URL is empty")
        else:
            is_valid, error_msg = validate_url(repo_url)
            if not is_valid:
                errors.append(f"Repository URL unreachable: {error_msg}")
            else:
                # Validate path if present
                if "path" in plugin and plugin["path"]:
                    path = plugin["path"]
                    is_valid, error_msg = validate_repo_path(repo_url, path)
                    if not is_valid:
                        errors.append(f"Path validation failed: {error_msg}")
                    elif error_msg:  # Warning message (unsupported service)
                        print(f" {YELLOW}({error_msg}){RESET}", end="")

                # Validate plugin name and id match repository plugin.json
                repo_plugin_data, error_msg = fetch_plugin_json(
                    repo_url,
                    plugin.get("path", "")
                )
                if repo_plugin_data is None:
                    errors.append(f"Failed to fetch repository plugin.json: {error_msg}")
                else:
                    # Validate name match
                    if "name" in plugin:
                        repo_plugin_name = repo_plugin_data.get("name")
                        if not repo_plugin_name:
                            errors.append("Repository plugin.json is missing 'name' field")
                        elif repo_plugin_name != plugin_name:
                            errors.append(
                                f"Name mismatch: registry has '{plugin_name}' but "
                                f"repository plugin.json has '{repo_plugin_name}'"
                            )

                    # Validate id match
                    if "id" in plugin:
                        repo_plugin_id = repo_plugin_data.get("id")
                        plugin_id = plugin["id"]
                        if not repo_plugin_id:
                            errors.append("Repository plugin.json is missing 'id' field")
                        elif repo_plugin_id != plugin_id:
                            errors.append(
                                f"ID mismatch: registry has '{plugin_id}' but "
                                f"repository plugin.json has '{repo_plugin_id}'"
                            )

    return errors


def get_changed_plugin_files() -> set[str]:
    """
    Return the set of plugin filenames changed in the current PR.

    Reads the CHANGED_PLUGINS environment variable (newline-separated paths
    like "plugins/foo.json"), as given.
    An empty set means either no env var was set or no plugin files changed.
    """
    raw = os.environ.get("CHANGED_PLUGINS", "").strip()
    if not raw:
        return set()
    return {p.strip() for p in raw.splitlines() if p.strip()}


def main():
    """Main validation entry point."""
    repo_root = Path(__file__).parent.parent
    plugins_dir = repo_root / "plugins"

    if not plugins_dir.exists():
        print(f"{RED}Error: plugins/ directory not found{RESET}")
        sys.exit(1)

    plugin_files = [f for d in PLUGIN_DIRS for f in d.glob("*.json")]

    if not plugin_files:
        print(f"{YELLOW}Warning: No plugin files found in plugins/{RESET}")
        sys.exit(0)

    changed_files = get_changed_plugin_files()

    if changed_files:
        plugin_files = [
            f for f in plugin_files if f.relative_to(repo_root).as_posix() in changed_files
        ]
        if not plugin_files:
            print(f"{GREEN}No plugin files changed in this PR, nothing to validate.{RESET}")
            sys.exit(0)

    print(f"Validating {len(plugin_files)} plugin(s)...\n")

    all_errors = {}

    for plugin_file in sorted(plugin_files):
        print(f"Checking {plugin_file.name}...", end=" ")
        errors = validate_plugin(plugin_file)

        if errors:
            print(f"{RED}FAILED{RESET}")
            all_errors[plugin_file.name] = errors
        else:
            print(f"{GREEN}OK{RESET}")

    # Print summary
    print()
    if all_errors:
        print(f"{RED}Validation failed for {len(all_errors)} plugin(s):{RESET}\n")
        for filename, errors in all_errors.items():
            print(f"{RED}✗ {filename}{RESET}")
            for error in errors:
                print(f"  - {error}")
            print()
        sys.exit(1)
    else:
        print(f"{GREEN}All plugins validated successfully!{RESET}")
        sys.exit(0)


if __name__ == "__main__":
    main()
