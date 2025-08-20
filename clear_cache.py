import os
import shutil

def clear_webdriver_cache():
    """Clear all WebDriver Manager cache locations"""
    cache_locations = [
        os.path.expanduser("~/.wdm"),
        os.path.join(os.path.expanduser("~"), "AppData", "Local", ".wdm"),
        os.path.join(os.path.expanduser("~"), "AppData", "Roaming", ".wdm"),
        os.path.join(os.getcwd(), ".wdm"),
        # Windows specific locations
        os.path.join(os.environ.get('USERPROFILE', ''), '.wdm'),
        os.path.join(os.environ.get('LOCALAPPDATA', ''), '.wdm'),
    ]
    
    for cache_path in cache_locations:
        if os.path.exists(cache_path):
            try:
                shutil.rmtree(cache_path)
                print(f"✓ Cleared cache at: {cache_path}")
            except Exception as e:
                print(f"✗ Failed to clear {cache_path}: {e}")
        else:
            print(f"- No cache found at: {cache_path}")

if __name__ == "__main__":
    clear_webdriver_cache()
    print("\nCache clearing completed!")
