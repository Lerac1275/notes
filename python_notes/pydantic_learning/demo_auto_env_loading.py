"""
Demonstration: Pydantic Automatic .env File Loading

This script demonstrates how Pydantic BaseSettings can automatically load
variables from .env files WITHOUT any explicit loading code.

Before running:
1. Make sure TEST_SETTING="A letter" is in your .env file
2. Install dependencies: pip install pydantic pydantic-settings

Run: python demo_auto_env_loading.py
"""

import os
from pydantic import BaseModel
from pydantic_settings import BaseSettings, SettingsConfigDict


print("="*70)
print("PYDANTIC AUTOMATIC .ENV LOADING DEMONSTRATION")
print("="*70)


# ============================================================================
# SCENARIO 1: BaseModel (Regular Pydantic) - NO AUTO LOADING
# ============================================================================

print("\n📦 SCENARIO 1: Using BaseModel (regular Pydantic)")
print("-" * 70)

class RegularModel(BaseModel):
    """Regular BaseModel does NOT automatically load from .env"""
    test_setting: str = "default value"

try:
    regular = RegularModel()
    print(f"✗ test_setting = '{regular.test_setting}'")
    print("   ↳ BaseModel uses the default value")
    print("   ↳ Does NOT read from .env automatically")
except Exception as e:
    print(f"✗ Error: {e}")


# ============================================================================
# SCENARIO 2: BaseSettings WITHOUT env_file Config - ONLY READS ENV VARS
# ============================================================================

print("\n📦 SCENARIO 2: Using BaseSettings WITHOUT env_file config")
print("-" * 70)

class SettingsNoEnvFile(BaseSettings):
    """BaseSettings without env_file - reads from environment variables only"""
    test_setting: str = "default value"

settings_no_file = SettingsNoEnvFile()
print(f"✗ test_setting = '{settings_no_file.test_setting}'")
print("   ↳ BaseSettings without env_file reads ONLY from environment variables")
print("   ↳ Since TEST_SETTING is not in environment (only in .env), uses default")
print(f"   ↳ Environment variable TEST_SETTING exists: {os.getenv('TEST_SETTING') is not None}")


# ============================================================================
# SCENARIO 3: BaseSettings WITH env_file Config - AUTOMATIC LOADING! ✨
# ============================================================================

print("\n📦 SCENARIO 3: Using BaseSettings WITH env_file config")
print("-" * 70)

class SettingsWithEnvFile(BaseSettings):
    """BaseSettings WITH env_file - automatically loads from .env! ✨"""
    model_config = SettingsConfigDict(
        env_file='.env',  # This tells Pydantic to read from .env
        env_file_encoding='utf-8',
        extra='ignore'  # Ignore extra variables in .env that aren't defined here
    )

    test_setting: str = "default value"

settings_with_file = SettingsWithEnvFile()
print(f"✓ test_setting = '{settings_with_file.test_setting}'")
print("   ↳ BaseSettings WITH env_file automatically loaded from .env!")
print("   ↳ NO explicit loading code needed")
print("   ↳ NO python-dotenv needed")
print("   ↳ It just works! ✨")


# ============================================================================
# SCENARIO 4: Multiple Settings from .env
# ============================================================================

print("\n📦 SCENARIO 4: Loading multiple variables from .env")
print("-" * 70)

class AppConfig(BaseSettings):
    """Load multiple settings from .env automatically"""
    model_config = SettingsConfigDict(
        env_file='.env',
        env_file_encoding='utf-8',
        case_sensitive=False,  # TEST_SETTING matches test_setting
        extra='ignore'  # Ignore extra vars in .env
    )

    # These will be loaded from .env if they exist
    test_setting: str = "default"
    app_name: str = "default_app"
    debug: bool = False
    database_url: str = "sqlite://default.db"
    api_timeout: int = 30

config = AppConfig()
print(f"✓ test_setting    = '{config.test_setting}'")
print(f"✓ app_name        = '{config.app_name}'")
print(f"✓ debug           = {config.debug}")
print(f"✓ database_url    = '{config.database_url}'")
print(f"✓ api_timeout     = {config.api_timeout}")
print("\n   ↳ All loaded automatically from .env (or defaults if not in .env)")


# ============================================================================
# SCENARIO 5: Priority Order Demonstration
# ============================================================================

print("\n📦 SCENARIO 5: Priority order (what overrides what)")
print("-" * 70)

# First, set an environment variable
os.environ['TEST_PRIORITY'] = 'from_environment'

# Create a temp .env-like content for demo
# (In reality, this would be in your .env file)
print("\nImagine .env contains: TEST_PRIORITY=from_env_file")

class PriorityDemo(BaseSettings):
    model_config = SettingsConfigDict(env_file='.env', extra='ignore')
    test_priority: str = "default_value"

# Show the priority order
print("\nPRIORITY ORDER (highest to lowest):")
print("  1. Constructor arguments (highest)")
print("  2. Environment variables")
print("  3. .env file")
print("  4. Default values (lowest)")

priority1 = PriorityDemo(test_priority="from_constructor")
print(f"\n  With constructor arg: '{priority1.test_priority}'")

priority2 = PriorityDemo()
print(f"  Without constructor: '{priority2.test_priority}' (from environment)")

# Clean up
del os.environ['TEST_PRIORITY']


# ============================================================================
# SUMMARY
# ============================================================================

print("\n" + "="*70)
print("📚 SUMMARY: How Pydantic Auto-Loads from .env")
print("="*70)
print("""
YES, Pydantic CAN automatically load from .env files!

Requirements:
  1. ✓ Use BaseSettings (from pydantic_settings)
  2. ✓ Set env_file='.env' in model_config
  3. ✓ That's it! No manual loading needed

What happens automatically:
  • Pydantic reads the .env file when the class is instantiated
  • Variables are matched to field names (case-insensitive by default)
  • Type coercion happens automatically (str → int, bool, etc.)
  • You never need to call load_dotenv() or read the file manually

What does NOT work:
  ✗ Regular BaseModel (only BaseSettings has this feature)
  ✗ BaseSettings without env_file config (only reads from environment)

Priority when same variable exists multiple places:
  Constructor args > Environment variables > .env file > Default values
""")
print("="*70)
