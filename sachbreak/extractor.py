"""Pull third-party package names out of an AI answer (Python and JavaScript)."""
import ast
import re
import sys

PY_ALIASES = {
    "cv2": "opencv-python", "sklearn": "scikit-learn", "PIL": "pillow",
    "bs4": "beautifulsoup4", "yaml": "pyyaml", "dotenv": "python-dotenv",
    "Crypto": "pycryptodome", "jwt": "pyjwt", "docx": "python-docx",
    "pptx": "python-pptx", "fitz": "pymupdf", "serial": "pyserial",
    "dateutil": "python-dateutil", "skimage": "scikit-image",
    "MySQLdb": "mysqlclient", "psycopg2": "psycopg2", "telegram": "python-telegram-bot",
    "googleapiclient": "google-api-python-client",
    "google.generativeai": "google-generativeai", "google.genai": "google-genai",
    "google.cloud.storage": "google-cloud-storage",
}
NODE_BUILTINS = set("""assert async_hooks buffer child_process cluster console constants crypto
dgram diagnostics_channel dns domain events fs http http2 https inspector module net os path
perf_hooks process punycode querystring readline repl stream string_decoder sys timers tls
trace_events tty url util v8 vm wasi worker_threads zlib""".split())

FENCE = re.compile(r"```([\w+-]*)[^\n]*\n(.*?)(?:```|\Z)", re.S)
INLINE = re.compile(r"`([^`\n]+)`")
# A command must START the line or snippet, so Hinglish prose such as
# "pip install karo phir run karo" is never read as package names.
PIP = re.compile(r"^\s*(?:[$>!%]\s*)?(?:python3?\s+-m\s+)?pip3?\s+install\s+(.+)$")
NPM = re.compile(r"^\s*(?:[$>]\s*)?(?:npm\s+(?:install|i|add)|yarn\s+add|pnpm\s+(?:add|install))\s+(.+)$")
PY_NAME = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)(?:\[[^\]]*\])?(?:[=<>!~].*)?$")
JS_NAME = re.compile(r"^((?:@[a-z0-9~-][a-z0-9._~-]*/)?[a-z0-9~-][A-Za-z0-9._~-]*)(?:@[^/]*)?$")
JS_IMPORT = re.compile(
    r"""(?:\brequire\s*\(\s*|\bimport\s*\(\s*|^\s*import\s+|\bfrom\s+)['"]([^'"\n]+)['"]""", re.M)
PY_LINE = re.compile(r"^\s*(?:from\s+([\w.]+)\s+import\b|import\s+([\w.]+(?:\s*,\s*[\w.]+)*))", re.M)


def _map_module(module):
    parts = module.split(".")
    for end in range(len(parts), 0, -1):
        key = ".".join(parts[:end])
        if key in PY_ALIASES:
            return PY_ALIASES[key]
    top = parts[0]
    return None if top in sys.stdlib_module_names else top


def _python_modules(code):
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError):
        found = []
        for frm, imp in PY_LINE.findall(code):
            found += [frm] if frm else [m.strip() for m in imp.split(",")]
        return [m for m in found if not m.startswith(".")]
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found += [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            # "from google import genai" -> google.genai
            if node.module in ("google", "google.cloud"):
                found += [f"{node.module}.{a.name}" for a in node.names]
            else:
                found.append(node.module)
    return found


def _install_args(args, pattern):
    args = re.split(r"\s*(?:&&|\|\||;|#)", args)[0]
    skip_next = False
    for token in args.split():
        token = token.strip("\"'")
        if skip_next:
            skip_next = False
        elif token in ("-r", "-c", "-e", "-i", "--index-url", "--extra-index-url", "--prefix"):
            skip_next = True
        elif not token.startswith(("-", ".", "/", "http", "git+")):
            match = pattern.match(token)
            if match and not token.endswith((".txt", ".whl", ".tar.gz", ".tgz")):
                yield match.group(1)


def extract_packages(text):
    """Return sorted [{"name", "ecosystem", "source"}]; source is install or import."""
    found = {}

    def add(name, ecosystem, source):
        key = (ecosystem, name.lower().replace("_", "-") if ecosystem == "pypi" else name)
        if key not in found or source == "install":
            found[key] = source

    blocks = FENCE.findall(text)
    prose = FENCE.sub("\n", text)
    command_lines = INLINE.findall(prose) + prose.splitlines()
    for _, code in blocks:
        command_lines += code.replace("\\\n", " ").splitlines()
    for line in command_lines:
        for regex, pattern, eco in ((PIP, PY_NAME, "pypi"), (NPM, JS_NAME, "npm")):
            match = regex.match(line)
            if match:
                for name in _install_args(match.group(1), pattern):
                    add(name, eco, "install")

    for lang, code in blocks:
        lang = lang.lower()
        is_js = lang in ("js", "javascript", "jsx", "ts", "tsx", "typescript", "node") or (
            not lang and re.search(r"require\(|from\s+['\"]", code))
        if is_js:
            for spec in JS_IMPORT.findall(code):
                if spec.startswith((".", "/", "node:", "@/", "~/", "http")):
                    continue
                parts = spec.split("/")
                name = "/".join(parts[:2]) if spec.startswith("@") else parts[0]
                if name not in NODE_BUILTINS and JS_NAME.match(name):
                    add(name, "npm", "import")
        elif lang in ("", "py", "python", "python3", "ipython"):
            for module in _python_modules(code):
                name = _map_module(module)
                if name:
                    add(name, "pypi", "import")

    return [{"name": n, "ecosystem": e, "source": s} for (e, n), s in sorted(found.items())]
