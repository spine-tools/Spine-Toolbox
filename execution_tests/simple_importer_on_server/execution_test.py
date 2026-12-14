import os
from pathlib import Path
import subprocess
import sys
import unittest
import zmq
from spine_engine.server.engine_server import EngineServer, ServerSecurityModel
from spinedb_api import DatabaseMapping, create_new_spine_database
from spinedb_api.helpers import sqlite_url_string
from spinetoolbox.config import PROJECT_ZIP_FILENAME


class RunSimpleImporterOnServer(unittest.TestCase):
    _root_path = Path(__file__).parent
    _db_path = _root_path / ".spinetoolbox" / "items" / "ds1" / "DS1.sqlite"
    _zip_fname = PROJECT_ZIP_FILENAME + ".zip"
    _zip_fpath = _root_path.parent / _zip_fname
    _port = 58003

    def setUp(self):
        try:
            self.service = EngineServer("tcp", self._port, ServerSecurityModel.NONE, "")
        except Exception as e:
            # If this happens frequently, we should change the port number or assign the port number dynamically.
            # If done dynamically, the client .cfg files must be written by the test
            self.fail(f"EngineServer startup failed: {type(e).__name__}: {e}")
        self.context = zmq.Context()
        self.socket = self.context.socket(zmq.DEALER)
        self.socket.identity = "Worker1".encode("ascii")
        self.socket.connect(f"tcp://localhost:{self._port}")
        self.pull_socket = self.context.socket(zmq.PULL)
        self.poller = zmq.Poller()
        self.poller.register(self.socket, zmq.POLLIN)
        self.poller.register(self.pull_socket, zmq.POLLIN)
        self.make_db_for_ds1(self._db_path)

    def tearDown(self):
        self.service.close()
        if not self.socket.closed:
            self.socket.setsockopt(zmq.LINGER, 0)
            self.socket.close()
        if not self.pull_socket.closed:
            self.pull_socket.setsockopt(zmq.LINGER, 0)
            self.pull_socket.close()
        if not self.context.closed:
            self.context.term()
        if self._zip_fpath.exists():
            os.remove(self._zip_fpath)

    def make_db_for_ds1(self, p):
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        if self._db_path.exists():
            self._db_path.unlink()
        self._db_url = sqlite_url_string(self._db_path)
        engine = create_new_spine_database(self._db_url)
        engine.dispose()

    def test_execution(self):
        # Check that DS1.sqlite is empty
        with DatabaseMapping(self._db_url) as db_map:
            entities = db_map.get_items("entity")
            self.assertEqual(0, len(entities))
        db_map.close()
        completed = subprocess.run(
            (
                sys.executable,
                "-m",
                "spinetoolbox",
                "--execute-only",
                "--execute-remotely",
                "server.cfg",
                str(self._root_path),
            ),
            timeout=60,
            capture_output=True,
            text=True,
        )
        self.assertEqual(
            completed.returncode,
            0,
            msg=f"\nSTDOUT:\n{completed.stdout}\n\nSTDERR:\n{completed.stderr}",
        )
        # Check that entities are now in DB
        with DatabaseMapping(self._db_url) as db_map:
            entities = db_map.get_items("entity")
            self.assertEqual(3, len(entities))
            for entity in entities:
                if entity["id"].db_id == 1:
                    self.assertEqual("Factory1", entity["name"])
                elif entity["id"].db_id == 2:
                    self.assertEqual("Factory2", entity["name"])
                elif entity["id"].db_id == 3:
                    self.assertEqual("Factory3", entity["name"])
                else:
                    self.fail()
        db_map.close()


if __name__ == "__main__":
    unittest.main()
