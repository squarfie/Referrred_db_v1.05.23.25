import re

from django.http import HttpResponseBadRequest
from django.utils.html import format_html

VALID_RIS = frozenset(("", "R", "I", "S", "NS", "SDD"))
RIS_PREFIXES = ("disk_enris_", "mic_enris_", "retest_disk_enris_", "retest_mic_enris_")


def validate_ris_post(request):
    if request.method != "POST":
        return None
    data = request.POST.copy()
    for key, values in data.lists():
        if not key.startswith(RIS_PREFIXES):
            name = key.removeprefix("retest_")
            if name.startswith("mic_operand_"):
                normalized = [value.strip() for value in values]
                if any(value not in ("", "<", ">", "=") for value in normalized):
                    return HttpResponseBadRequest(format_html(
                        "Invalid MIC operand in {}. Enter &lt;, &gt;, = or leave blank.", key
                    ))
                data.setlist(key, normalized)
                continue
            pattern = None
            if name.startswith("disk_"):
                pattern = r"[0-9]+"
            elif name.startswith("mic_") and not name.startswith("mic_operand_"):
                pattern = r"(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)"
            if pattern is not None:
                normalized = [value.strip() for value in values]
                if any(value and not re.fullmatch(pattern, value) for value in normalized):
                    return HttpResponseBadRequest(format_html(
                        "Invalid numeric test result in {}. Enter a number or leave blank.", key
                    ))
                data.setlist(key, normalized)
            continue
        normalized = [value.strip().upper() for value in values]
        if any(value not in VALID_RIS for value in normalized):
            return HttpResponseBadRequest(format_html(
                "Invalid RIS in {}. Allowed: R, I, S, NS, SDD or blank. "
                "Go back and correct the interpretation. No encoding changes were saved.", key
            ))
        data.setlist(key, normalized)
    request.POST = data
    return None
