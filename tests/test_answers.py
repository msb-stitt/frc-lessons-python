"""Each lesson's code, split from its patch for the pages to include."""

from frcbook.answers import Change, split

PATCH = """diff --git a/robot.py b/robot.py
index 1111111..2222222 100644
--- a/robot.py
+++ b/robot.py
@@ -1,3 +1,4 @@ class Robot(LoggedRobot):
 import os
+import wpilib
\x20
 x = 1
diff --git a/subsystems/drive/driveio.py b/subsystems/drive/driveio.py
new file mode 100644
index 0000000..3333333
--- /dev/null
+++ b/subsystems/drive/driveio.py
@@ -0,0 +1,2 @@
+class DriveIO:
+    pass
diff --git a/deploy/pathplanner/autos/Example Auto.auto b/deploy/pathplanner/autos/Example Auto.auto
new file mode 100644
index 0000000..4444444
--- /dev/null
+++ b/deploy/pathplanner/autos/Example Auto.auto
@@ -0,0 +1 @@
+{}
"""


def test_a_patch_splits_into_each_file_it_changes_or_adds() -> None:
    assert split(PATCH) == [
        Change(
            "robot.py",
            False,
            "@@ line 1: class Robot(LoggedRobot)\n import os\n+import wpilib\n \n x = 1\n",
        ),
        Change("subsystems/drive/driveio.py", True, "@@ line 1\n+class DriveIO:\n+    pass\n"),
        Change("deploy/pathplanner/autos/Example Auto.auto", True, "@@ line 1\n+{}\n"),
    ]


def test_an_empty_file_added_has_no_hunks() -> None:
    empty = (
        "diff --git a/util/__init__.py b/util/__init__.py\n"
        "new file mode 100644\nindex 0000000..e69de29\n"
    )
    assert split(empty) == [Change("util/__init__.py", True, "")]


def test_an_empty_patch_changes_nothing() -> None:
    assert split("") == []
