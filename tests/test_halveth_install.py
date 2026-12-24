"""Static and synthetic tests of the opt-in Bash setup. No network or personal shell."""
import ast
import hashlib
import os
from pathlib import Path
import shlex
import subprocess
import shutil
import tempfile
import unittest
from unittest.mock import patch


BASE = Path(__file__).resolve().parents[1]/"tools"/"halveth"
ENTRY = BASE/"einrichten.bash"


class SetupContract(unittest.TestCase):
    def helpers(self, home):
        py = ENTRY.read_text("utf-8").split("<<'PY'\n", 1)[1].split("\nPY\n", 1)[0]
        tree = ast.parse(py)
        tree.body = [n for n in tree.body if isinstance(n, ast.FunctionDef)
                     and n.name in ("git_source", "require", "settings")]
        context = dict(os=os, shlex=shlex, subprocess=subprocess, shutil=shutil,
                       tempfile=tempfile, home=home)
        exec(compile(tree, str(ENTRY), "exec"), context)
        return context

    def test_persistent_state_selection(self):
        with tempfile.TemporaryDirectory() as d:
            target = Path(d)/"local user's state"
            with patch.dict(os.environ, {"HALVETH_LOCAL_STATE":str(target),
                                         "HALVETH_FEGEFEUER":str(target/"ledger"),
                                         "HALVETH_STATION_PATH":str(target/"station")}, clear=True):
                result = self.helpers(Path(d))["settings"]().decode()
            self.assertIn("HALVETH_LOCAL_STATE="+shlex.quote(str(target)),result)
            self.assertIn("export HALVETH_LOCAL_STATE",result)
            self.assertIn("HALVETH_STATION_PATH="+shlex.quote(str(target/"station")),result)
            self.assertIn("HALVETH_FEGEFEUER="+shlex.quote(str(target/"ledger")),result)

    def test_fallback_reads_exact_revision(self):
        commit = "b"*40
        def fake(cmd, **kwargs):
            if "fetch" in cmd:
                raise subprocess.CalledProcessError(1,cmd)
            if cmd[0]=="git":
                return subprocess.CompletedProcess(cmd,0,b"")
            if "/commits/" in cmd[2]:
                self.assertTrue(cmd[2].endswith("/"+commit))
                return subprocess.CompletedProcess(cmd,0,commit.encode())
            self.assertEqual(cmd[2],"repos/owner/repo/contents/source?ref="+commit)
            return subprocess.CompletedProcess(cmd,0,b"checked source")
        with patch.object(subprocess,"run",side_effect=fake), patch.object(shutil,"which",return_value="gh"):
            result=self.helpers(None)["git_source"]("owner/repo",commit,{"source":"target"})
        self.assertEqual(result,{"target":b"checked source"})

    def test_literal_release_sources(self):
        text = ENTRY.read_text("utf-8")
        py = text.split("<<'PY'\n", 1)[1].split("\nPY\n", 1)[0]
        tree = ast.parse(py)
        pins = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
                    and isinstance(n.targets[0], ast.Name) and n.targets[0].id=="pins")
        self.assertIn("runtime.bash", pins)
        self.assertIn("fegefeuer/occurrences.py", pins)
        for file, value in pins.items():
            self.assertRegex(value, r"^[a-f0-9]{64}$")
            if "/" not in file:
                self.assertEqual(value, hashlib.sha256((BASE/file).read_bytes()).hexdigest(), file)

    @unittest.skipUnless(shutil.which("bash") and __import__("os").name != "nt", "POSIX Bash")
    def test_parses_and_requires_sourcing(self):
        subprocess.run(["bash","-n",str(ENTRY)],check=True)
        p=subprocess.run(["bash",str(ENTRY)],capture_output=True,timeout=10)
        self.assertEqual(p.returncode,2)
        self.assertIn(b"source",p.stderr)

    @unittest.skipUnless(shutil.which("bash") and os.name!="nt","POSIX path equivalence")
    def test_existing_shell_symlink_and_station(self):
        # Use the actual shell wrapper. Fake only the staged application and data.
        script = ENTRY.read_text("utf-8").split("if _hvb_start \"$@\";",1)[0]
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            home=root/"user"
            folder=home/".local/share/halveth/betrieb-20261224-r5"
            folder.mkdir(parents=True)
            link=root/"alias home"
            link.symlink_to(home, target_is_directory=True)
            for name in ("local.bash","runtime.bash"):
                (folder/name).touch()
            station=root/"separate station"
            station.mkdir()
            (station/"audit.py").touch()
            env=dict(os.environ, HOME=str(link), HALVETH_STATION_PATH=str(station),
                     REAL_DIR=str(folder), HALVETH_REVIEW_BRANCH="")
            p=subprocess.run(["bash","--noprofile","--norc","-s"],cwd=root,env=env,
                input=script+r'''
_hvb_sources() { return 0; }
_halveth_audit_check() { return 0; }
halveth() {
  case "$*" in
    "status --bindings") return 1 ;;
    "quantus audit --full") echo full; return 2 ;;
    "status --ohne-erweiterung") echo restored ;;
    *) return 99 ;;
  esac
}
_halveth_audit_dir=$REAL_DIR
_halveth_audit_installed=$(declare -f halveth)
_hvb_start --full
[[ $? == 1 ]] || exit 4
_hvb_start --remove || exit 5
''',capture_output=True,timeout=20, text=True)
            self.assertEqual(p.returncode,0,p.stdout+p.stderr)
            self.assertIn("full\n", p.stdout)
            self.assertIn("restored\n",p.stdout)

    def test_late_private_checkout_after_incomplete_setup(self):
        # No network access and no production code from an external source.
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            setup=ENTRY.read_text("utf-8").split("<<'PY'\n",1)[1].split("\nPY\n",1)[0]
            stage=setup.split('\ntry:\n    if action=="stage":',1)[0]
            ns={}
            with patch("sys.argv",["stage","stage",str(root),"bash",""]):
                exec(compile(stage,str(ENTRY),"exec"),ns)
            dest=ns["dest"]
            files={"runtime.bash":b"true","local.bash":b"# as installed"}
            ns["pins"]={"runtime.bash":ns["digest"](files["runtime.bash"])}
            ns["fill"](dest,files)
            ns["store"](dest/"release.json",ns["receipt"](files,ns["console"][1]))
            ns["station"]="operator/checked@"+"b"*40
            ns["git_source"]=lambda *args:{k:b"# fixture" for k in ns["private"]}
            ns["stage"]()
            self.assertTrue((dest/"station/audit.py").is_file())
            self.assertTrue((dest/"studio/studio_node.py").is_file())
            ns["git_source"]=lambda *args:self.fail("second request")
            ns["stage"]()
            self.assertEqual((dest/"local.bash").read_bytes(),files["local.bash"])
            (dest/"station/audit.py").write_bytes(b"edited")
            with self.assertRaisesRegex(ValueError,"Lokale Änderung"):
                ns["stage"]()


    def test_inherit_pause_policy_without_login(self):
        setup=ENTRY.read_text("utf-8").split("<<'PY'\n",1)[1].split("\nPY\n",1)[0]
        with tempfile.TemporaryDirectory() as d:
            base=Path(d)/".local/share/halveth"
            old=base/"betrieb-20261224-r4/arbeit.aktiv"
            new=base/"betrieb-20261224-r5/arbeit.aktiv"
            old.parent.mkdir(parents=True)
            old.write_bytes(b"pc pi\n")
            with patch("sys.argv",["setup","install",d,"bash",""]), patch.object(subprocess,"run") as run:
                exec(compile(setup,str(ENTRY),"exec"),{})
                self.assertEqual(new.read_bytes(),old.read_bytes())
                self.assertEqual(run.call_count,1)
                self.assertIn("-n",run.call_args.args[0])
                new.write_bytes(b"unknown")
                with self.assertRaises(SystemExit):
                    exec(compile(setup,str(ENTRY),"exec"),{})
                self.assertEqual(new.read_bytes(),b"unknown")
