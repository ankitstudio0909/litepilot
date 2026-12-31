# LitePilot

An offline-first command-line productivity assistant designed for people using older computers and limited internet. The runtime is one Python file and uses only the standard library: no local model, no large GUI framework, and no package downloads.

**Status:** v0.1.0, initial release. No adoption statistics or broad hardware compatibility claims yet. Linux and Python 3.12 smoke-tested; Windows verification is welcome.

## Get started
Requires Python 3.9+ with SQLite support. Download the source and run it from the extracted directory:

- Windows: `py litepilot.py`
- Linux/macOS: `python3 litepilot.py`

Type `/help`. For example:
```text
lite> /todo Revise science
Added task #1.
lite> /note Read chapter 2
Saved note #1.
lite> /calc (12+8)*5
100
lite> /todos
[ ] #1 Revise science
```

### Feature list
| Command | Action |
|---|---|
| /note TEXT | Save a local note |
| /notes [QUERY] | Find notes |
| /todo TEXT | Add a task |
| /todos | View tasks |
| /done ID | Mark task complete |
| /calc EXPR | Bounded arithmetic without eval |
| /time | Local time |
| /search QUERY | Search in your browser |
| /open URL | Open a regular web URL |
| /ask QUESTION | Optional AI chat (requires network and API configuration) |

Run a command once using `python3 litepilot.py -c "/calc 7*8"`. Use `--db PATH` for a different local data file.

### Optional online AI
LitePilot does not include or bundle an AI model. Configure a trusted OpenAI-compatible chat-completions provider if desired. The provider's own pricing, age restrictions and terms apply; API usage is not guaranteed free. The configured URL must be the full HTTPS chat-completions endpoint.

On Linux/macOS:
```sh
export LITEPILOT_API_URL="https://YOUR_PROVIDER/v1/chat/completions"
export LITEPILOT_MODEL="YOUR_MODEL"
# Avoid putting a real API key in shell history:
read -rs LITEPILOT_API_KEY
export LITEPILOT_API_KEY
python3 litepilot.py
```
On Windows PowerShell, set equivalent process environment variables. Do not put API keys in source code, commits, or screenshots.

Only the text you explicitly type after /ask is sent to the configured provider. Notes and tasks stay on your computer. AI-generated text is displayed, not executed. The API feature is optional; its live integration requires a configured account and has not been tested against a paid provider.

### Local data and privacy
The default SQLite database is `~/.litepilot/data.sqlite3`. It is not encrypted: protect your OS account and do not store passwords or sensitive records in it. Back up this file if you want to preserve tasks. No analytics or usage tracking is included.

### Tests and contributions
Use `python -m unittest discover -s tests -v` from the project directory. See [CONTRIBUTING.md](CONTRIBUTING.md) for bug reports and pull requests.

### Roadmap
- Test on older Windows 10 machines and document memory measurements.
- Add optional encrypted export and configurable shortcuts.
- Add additional local-language command aliases.

MIT licensed. Built with AI assistance and intended for genuine community contributions.
