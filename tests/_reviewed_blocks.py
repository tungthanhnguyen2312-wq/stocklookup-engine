"""Read the company HTML referenced by the private loader."""
import json


def reviewed_blocks(root):
    directory = root / "assets/js"
    loader = (directory / "private-reviewed-one-off.js").read_text(encoding="utf-8")
    parts = json.loads(loader.splitlines()[0].removeprefix("const reviewedParts = ").removesuffix(";"))
    blocks = {}
    for ticker, name in parts.items():
        payload = (directory / name).read_text(encoding="utf-8")
        value = payload.removeprefix("document.currentScript.reviewedHtml = ")
        blocks[ticker] = json.loads(value.rstrip().removesuffix(";"))
    return blocks
