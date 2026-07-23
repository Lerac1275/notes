"""
Setup Test Script

Run this script to verify your Pydantic learning environment is properly configured.

Usage:
    python 00_setup_test.py
"""

def test_imports():
    """Test that all required packages are installed."""
    print("Testing imports...")

    try:
        import pydantic
        print(f"✓ pydantic {pydantic.__version__}")
    except ImportError:
        print("✗ pydantic not installed. Run: pip install pydantic")
        return False

    try:
        import pydantic_settings
        print(f"✓ pydantic-settings installed")
    except ImportError:
        print("✗ pydantic-settings not installed. Run: pip install pydantic-settings")
        return False

    try:
        import dotenv
        print(f"✓ python-dotenv installed")
    except ImportError:
        print("⚠ python-dotenv not installed (optional). Run: pip install python-dotenv")

    return True


def test_basic_model():
    """Test basic Pydantic functionality."""
    print("\nTesting basic Pydantic model...")

    from pydantic import BaseModel, Field

    class TestModel(BaseModel):
        name: str
        age: int = Field(gt=0)

    try:
        user = TestModel(name="Test User", age=25)
        assert user.name == "Test User"
        assert user.age == 25
        print(f"✓ Basic model works: {user}")
    except Exception as e:
        print(f"✗ Basic model failed: {e}")
        return False

    return True


def test_env_loading():
    """Test environment variable loading."""
    print("\nTesting environment variable loading...")

    import os
    from pydantic_settings import BaseSettings

    # Set a test env var
    os.environ['TEST_APP_NAME'] = 'TestApp'
    os.environ['TEST_DEBUG'] = 'true'

    class TestSettings(BaseSettings):
        test_app_name: str = 'default'
        test_debug: bool = False

    try:
        settings = TestSettings()
        assert settings.test_app_name == 'TestApp'
        assert settings.test_debug is True
        print(f"✓ Environment loading works: app={settings.test_app_name}, debug={settings.test_debug}")
    except Exception as e:
        print(f"✗ Environment loading failed: {e}")
        return False
    finally:
        # Clean up
        del os.environ['TEST_APP_NAME']
        del os.environ['TEST_DEBUG']

    return True


def test_env_file():
    """Test .env file loading."""
    print("\nTesting .env file loading...")

    from pathlib import Path

    env_file = Path(__file__).parent / '.env'

    if not env_file.exists():
        print("⚠ .env file not found. Copy .env.example to .env")
        return True  # Not a critical failure

    print(f"✓ .env file exists at: {env_file}")

    from pydantic_settings import BaseSettings, SettingsConfigDict

    class EnvSettings(BaseSettings):
        model_config = SettingsConfigDict(env_file=str(env_file))

        app_name: str = 'default'

    try:
        settings = EnvSettings()
        print(f"✓ .env file loaded successfully. APP_NAME={settings.app_name}")
    except Exception as e:
        print(f"⚠ Could not load .env file: {e}")
        return True  # Not a critical failure

    return True


def test_validation():
    """Test Pydantic validation."""
    print("\nTesting validation...")

    from pydantic import BaseModel, ValidationError, Field

    class StrictModel(BaseModel):
        age: int = Field(ge=0, le=150)

    # Test valid data
    try:
        model = StrictModel(age=25)
        print(f"✓ Valid data accepted: age={model.age}")
    except Exception as e:
        print(f"✗ Valid data rejected: {e}")
        return False

    # Test invalid data
    try:
        model = StrictModel(age=200)
        print(f"✗ Invalid data accepted (should have been rejected)")
        return False
    except ValidationError:
        print(f"✓ Invalid data rejected correctly")

    return True


def check_jupyter():
    """Check if Jupyter is available."""
    print("\nChecking Jupyter installation...")

    try:
        import jupyter
        print("✓ Jupyter is installed")
        print("  You can run: jupyter notebook")
        return True
    except ImportError:
        print("⚠ Jupyter not installed (optional for notebooks)")
        print("  Install with: pip install jupyter")
        return True  # Not critical


def main():
    """Run all tests."""
    print("="*60)
    print("Pydantic Learning Environment - Setup Test")
    print("="*60)

    all_passed = True

    all_passed &= test_imports()
    all_passed &= test_basic_model()
    all_passed &= test_env_loading()
    all_passed &= test_env_file()
    all_passed &= test_validation()
    check_jupyter()  # Optional

    print("\n" + "="*60)
    if all_passed:
        print("✓ All critical tests passed!")
        print("\nYou're ready to start learning!")
        print("\nNext steps:")
        print("  1. Review README.md for learning path")
        print("  2. Start with 01_basics.ipynb")
        print("  3. Progress through the notebooks in order")
    else:
        print("✗ Some tests failed. Please install missing dependencies:")
        print("  pip install -r requirements.txt")
    print("="*60)


if __name__ == '__main__':
    main()
