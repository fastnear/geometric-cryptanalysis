# Contributing to Geometric Cryptanalysis

Thank you for your interest in contributing to this project! 🎉

## Quick Links

For comprehensive contribution guidelines, please see our detailed documentation:

📖 **[docs/COLLABORATION.md](docs/COLLABORATION.md)** - Complete collaboration guide

This document covers:
- Code of conduct
- Development workflow
- Testing requirements
- Pull request process
- Code style guidelines
- Security considerations

## Quick Start for Contributors

1. **Fork the repository** and clone your fork
2. **Install development dependencies**:
   ```bash
   # Python
   pip install -e .[dev]

   # Rust workspace
   cargo build --workspace

   # Web tooling
   cd web && npm install
   ```

3. **Set up pre-commit hooks** (optional but recommended):
   ```bash
   pip install pre-commit
   pre-commit install
   ```

4. **Make your changes** following our guidelines in [docs/COLLABORATION.md](docs/COLLABORATION.md)

5. **Run tests and quality checks**:
   ```bash
   # Python
   ruff check .
   ruff format .
   pytest tests/ -v

   # Rust
   cargo fmt --all
   cargo clippy --workspace
   cargo test --workspace

   # JavaScript
   cd web && npm run lint && npm run format:check
   ```

6. **Submit a pull request** with a clear description of your changes

## Reporting Issues

- **Security vulnerabilities**: See [SECURITY.md](SECURITY.md)
- **Bugs & feature requests**: [Open an issue](https://github.com/mikepurvis/geometric-cryptanalysis/issues)
- **Questions**: Check [docs/README.md](docs/README.md) first

## Code of Conduct

We are committed to providing a welcoming and inclusive environment. Please be respectful and professional in all interactions.

## License

By contributing, you agree that your contributions will be licensed under the Apache License 2.0. See [LICENSE](LICENSE) for details.

---

**Need help?** See [docs/COLLABORATION.md](docs/COLLABORATION.md) for detailed guidelines.
