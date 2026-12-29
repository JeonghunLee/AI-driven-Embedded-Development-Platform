"""Print a short title and labels for an issue of the forms "CI/CD", "CT", "PL", "HW", and "PT Request": the title says what to run, the labels how.

    [CT-REQUEST] CT-UART-001: fails sometimes
    CT_ID:CT-UART-001,mode:mock,repeat:10,interval:5,server:Server-JH

    [PL-REQUEST] PL-Sim_1-CI-CD-CT-MULTI-Hello-001
    PIPELINE_ID:PL-Sim_1-CI-CD-CT-MULTI-Hello-001,repeat:10,server:Server-JH

    [CI-CD-REQUEST] CI-HELLO-001, CD-HELLO-001: new compiler
    CI_ID:CI-HELLO-001,CD_ID:CD-HELLO-001,repeat:1,server:Server-JH

    [CI-CD-REQUEST] CD-HELLO-001: go back
    CD_ID:CD-HELLO-001,commit:6a48ae7,repeat:1,server:Server-JH

    [HW-REQUEST] BD-Filter, HW-PCB-FILTER-001
    BOARD_ID:BD-Filter,HW_ID:HW-PCB-FILTER-001,repeat:1,server:Server-JH

    [PT-REQUEST] PT-UART-001
    PATCH_ID:PT-UART-001,server:Server-JH

.github/workflows/issue_title.yml runs it. Anyone can write an issue, so only the choices of the form are taken over.
"""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "mcp"))

from pipeline_runner.issue_form import describe  # noqa: E402

if __name__ == "__main__":
    new_title, new_labels = describe(os.environ["TITLE"], os.environ["BODY"], ROOT / ".github" / "ISSUE_TEMPLATE")
    print(new_title, ",".join(new_labels), sep="\n")
