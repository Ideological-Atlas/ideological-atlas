# Contributing

Issues and pull requests are welcome, in Spanish or English.

- **Found a mistake or have an idea?** Open an issue. For an entry of the encyclopedia, link the page
  and a source that supports the change.
- **Want to change the code or the content?** Fork the repository, make the change in a branch and send
  a pull request that explains what it does and why. For a large change, open an issue first.
- **Security problem?** Do not open an issue. Write to support@ideologicalatlas.com.

The [README](README.md) explains how to run the project on your machine. Before sending a pull request:

```bash
make lint
make typecheck
make test
```

The catalogue and its images use Git LFS. To work only on the code, clone without them:

```bash
GIT_LFS_SKIP_SMUDGE=1 git clone https://github.com/Ideological-Atlas/ideological-atlas.git
```

Some backend tests read the catalogue and need `git lfs pull --include "content/fixtures/*.json"`.

Contributions are published under the [MIT License](LICENSE). Every change is reviewed before it is
merged, and only the maintainers deploy.
