# Pydantic V2 Learning Guide

This directory contains hands-on examples to help you master Pydantic v2, with special focus on environment variable handling and LLM output structuring.

## Setup

1. Install dependencies:
```bash
pip install -r requirements.txt
```

2. Copy the example environment file:
```bash
cp .env.example .env
```

3. Start with the notebooks in order, or jump to specific topics.

## Learning Path

### 1. **01_basics.ipynb** - Foundation
Start here to understand:
- BaseModel fundamentals
- Automatic type validation and coercion
- Field definitions with constraints
- Model methods and serialization

### 2. **02_env_variables.ipynb** - Environment Variables ⭐
**Most important for your work!** Learn:
- How Pydantic automatically reads environment variables
- Settings management with `pydantic-settings`
- Case sensitivity, prefixes, and nested configs
- `.env` file integration
- Common pitfalls and best practices

### 3. **03_advanced_validation.ipynb** - Custom Validation
Deep dive into:
- Field validators
- Model validators
- Custom validation logic
- Validation context

### 4. **04_llm_outputs.ipynb** - LLM API Structuring
Practical examples of:
- Structuring OpenAI API responses
- Structuring Anthropic API responses
- Nested models for complex outputs
- Error handling with LLMs

### 5. **05_common_patterns.py** - Reference Script
Quick reference for:
- Common patterns you'll use daily
- Copy-paste ready examples
- Best practices

## Quick Tips

- Pydantic v2 is **significantly different** from v1 - if you see old tutorials, check the version
- Use `model_dump()` instead of `dict()` (v1 method)
- Use `model_validate()` instead of `parse_obj()` (v1 method)
- Environment variable support requires the `pydantic-settings` package (separate from pydantic)

## Files in this Directory

- `requirements.txt` - Python dependencies
- `.env.example` - Template for environment variables
- `.env` - Your actual environment variables (gitignored)
- `01-05` - Learning notebooks and scripts
