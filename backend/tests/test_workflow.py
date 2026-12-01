"""Local API integration tests. Run from the project root with python -m unittest discover -s backend/tests."""
import io, json, os, sys, tempfile, unittest, wave, zipfile
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
os.environ["ADC_DATABASE_URL"] = os.getenv("ADC_TEST_DATABASE_URL", "")
os.environ["ADC_DB_PATH"] = tempfile.mktemp(suffix=".sqlite3")
os.environ["ADC_AUDIO_DIR"] = tempfile.mkdtemp(prefix="adc-test-audio-")
os.environ["ADC_TOKEN_SECRET"] = "unit-test-only-secret"
from fastapi.testclient import TestClient
from app.main import app, db

class CollectionWorkflow(unittest.TestCase):
    def test_sentence_to_reviewed_dataset(self):
        with TestClient(app) as client:
            self.assertEqual(client.get("/api/v1/health").json()["status"], "ok")
            self.assertEqual(client.post("/api/v1/setup", json={"username":"admin", "password":"admin-test-password"}).status_code, 200)
            login = client.post("/api/v1/auth/login", json={"username":"admin", "password":"admin-test-password"})
            self.assertEqual(login.status_code, 200)
            admin = {"Authorization":"Bearer " + login.json()["access_token"]}
            lang = client.post("/api/v1/languages", headers=admin, json={"name":"Test Language", "iso_code":"tst"})
            self.assertEqual(lang.status_code, 200, lang.text)
            language_id = lang.json()["id"]
            dialect = client.post(f"/api/v1/languages/{language_id}/dialects", headers=admin, json={"name":"Central"})
            self.assertEqual(dialect.status_code, 200, dialect.text)
            def account(permission):
                result = client.post("/api/v1/users/bulk", headers=admin, json={"language_id":language_id, "dialect_id":dialect.json()["id"], "permissions":[permission], "quantity":1})
                self.assertEqual(result.status_code, 200, result.text)
                return result.json()["credentials"][0]
            def signed_in(user):
                result = client.post("/api/v1/auth/login", json={"username":user["username"], "password":user["password"]})
                self.assertEqual(result.status_code, 200, result.text)
                return {"Authorization":"Bearer " + result.json()["access_token"]}
            creator = account("CREATE_SENTENCES")
            with db() as connection:
                password_hash = connection.execute("SELECT password_hash FROM users WHERE username=?", (creator["username"],)).fetchone()["password_hash"]
            self.assertTrue(password_hash.startswith("$argon2id$"))
            creator_auth = signed_in(creator)
            sentence = client.post("/api/v1/sentences", headers=creator_auth, json={"text":"Mwaramutse", "english":"Good morning"})
            self.assertEqual(sentence.status_code, 200, sentence.text)
            sentence_id = sentence.json()["id"]
            self.assertEqual(client.post("/api/v1/sentences", headers=creator_auth, json={"text":"Mwaramutse", "english":"Good morning"}).status_code, 409)
            sentence_reviewer = account("REVIEW_SENTENCES")
            sentence_reviewer_auth = signed_in(sentence_reviewer)
            sentence_queue = client.get("/api/v1/reviews/sentences", headers=sentence_reviewer_auth)
            self.assertEqual(sentence_queue.status_code, 200)
            self.assertEqual(sentence_queue.json()[0]["id"], sentence_id)
            self.assertEqual(client.post(f"/api/v1/sentences/{sentence_id}/review", headers=sentence_reviewer_auth, json={"decision":"approved"}).status_code, 200)
            self.assertEqual(client.post("/api/v1/consent", headers=creator_auth, json={"scope":"PUBLIC_DATASET", "granted":True}).status_code, 200)
            recorder = account("RECORD_SENTENCES")
            recorder_auth = signed_in(recorder)
            recorder_id = client.get("/api/v1/me", headers=recorder_auth).json()["id"]
            assignment = client.post("/api/v1/assignments", headers=admin, params={"user_id":recorder_id, "sentence_id":sentence_id})
            self.assertEqual(assignment.status_code, 200, assignment.text)
            assignment_id = assignment.json()["id"]
            other_recorder=account("RECORD_SENTENCES")
            other_recorder_auth=signed_in(other_recorder)
            other_recorder_id=client.get("/api/v1/me",headers=other_recorder_auth).json()["id"]
            duplicate_assignment=client.post("/api/v1/assignments",headers=admin,params={"user_id":other_recorder_id,"sentence_id":sentence_id})
            self.assertEqual(duplicate_assignment.status_code,409)
            self.assertEqual(client.get("/api/v1/assignments/mine",headers=other_recorder_auth).json(),[])
            recorder_tasks=client.get("/api/v1/assignments/mine",headers=recorder_auth)
            self.assertEqual(recorder_tasks.status_code,200)
            self.assertEqual(recorder_tasks.json()[0]["text"],"Mwaramutse")
            self.assertNotIn("english",recorder_tasks.json()[0])
            wav_data = io.BytesIO()
            with wave.open(wav_data, "wb") as audio:
                audio.setnchannels(1); audio.setsampwidth(2); audio.setframerate(48000); audio.writeframes(b"\x00\x00" * 480)
            upload = client.post(f"/api/v1/recordings/{assignment_id}/upload", headers={**recorder_auth, "Content-Type":"audio/wav"}, params={"duration_seconds":0.01,"sample_rate":48000}, content=wav_data.getvalue())
            self.assertEqual(upload.status_code, 200, upload.text)
            retry = client.post(f"/api/v1/recordings/{assignment_id}/upload", headers={**recorder_auth, "Content-Type":"audio/wav"}, content=wav_data.getvalue())
            self.assertTrue(retry.json()["idempotent"])
            reviewer = account("REVIEW_RECORDINGS")
            reviewer_auth = signed_in(reviewer)
            recording_queue = client.get("/api/v1/reviews/recordings", headers=reviewer_auth)
            self.assertEqual(recording_queue.status_code, 200)
            self.assertEqual(recording_queue.json()[0]["id"], upload.json()["id"])
            audio = client.get(f"/api/v1/recordings/{upload.json()['id']}/audio", headers=reviewer_auth)
            self.assertEqual(audio.status_code, 200)
            self.assertTrue(audio.content.startswith(b"RIFF"))
            self.assertEqual(client.post(f"/api/v1/recordings/{upload.json()['id']}/review", headers=reviewer_auth, json={"decision":"approved"}).status_code, 200)
            self.assertEqual(client.post("/api/v1/consent", headers=recorder_auth, json={"scope":"PUBLIC_DATASET", "granted":True}).status_code, 200)
            training=client.get(f"/api/v1/datasets/{language_id}.zip?mode=full")
            self.assertEqual(training.status_code,200,training.text)
            with zipfile.ZipFile(io.BytesIO(training.content)) as package:
                sample=json.loads(package.read("metadata.jsonl").decode("utf-8").splitlines()[0])
                sample_id=upload.json()["id"]
                self.assertEqual(sample["sample_id"],sentence_id)
                self.assertEqual(sample["recording_id"],sentence_id)
                self.assertEqual(sample["sentence_id"],sentence_id)
                self.assertIn(f"audio/{sample_id}.wav",package.namelist())
                self.assertEqual(package.read(f"transcripts/sw/{sample_id}.txt").decode().strip(),"Mwaramutse")
                self.assertEqual(package.read(f"transcripts/en/{sample_id}.txt").decode().strip(),"Good morning")
                self.assertEqual(sample["sample_rate"],48000)
                self.assertEqual(sample["channels"],1)
                self.assertEqual(sample["bit_depth"],16)
                self.assertEqual(sample["review_status"],"approved")
            swahili_only=client.get(f"/api/v1/datasets/{language_id}.zip?mode=swahili")
            with zipfile.ZipFile(io.BytesIO(swahili_only.content)) as package:
                self.assertIn(f"transcripts/sw/{sentence_id}.txt",package.namelist())
                self.assertFalse(any(name.startswith("audio/") for name in package.namelist()))
            parallel=client.get(f"/api/v1/datasets/{language_id}.zip?mode=parallel")
            with zipfile.ZipFile(io.BytesIO(parallel.content)) as package:
                self.assertEqual(package.read(f"transcripts/en/{sentence_id}.txt").decode().strip(),"Good morning")
                self.assertFalse(any(name.startswith("audio/") for name in package.namelist()))
            other_language=client.post("/api/v1/languages",headers=admin,json={"name":"Other Language","iso_code":"oth"})
            other_id=other_language.json()["id"]
            other_creator_result=client.post("/api/v1/users/bulk",headers=admin,json={"language_id":other_id,"permissions":["CREATE_SENTENCES"],"quantity":1})
            self.assertEqual(other_creator_result.status_code,200,other_creator_result.text)
            other_creator=signed_in(other_creator_result.json()["credentials"][0])
            other_sentence=client.post("/api/v1/sentences",headers=other_creator,json={"text":"Sawubona","english":"Hello"})
            self.assertEqual(other_sentence.status_code,200,other_sentence.text)
            other_sentence_id=other_sentence.json()["id"]
            self.assertEqual(client.post(f"/api/v1/sentences/{other_sentence_id}/review",headers=sentence_reviewer_auth,json={"decision":"approved"}).status_code,200)
            self.assertEqual(client.post("/api/v1/consent",headers=other_creator,json={"scope":"PUBLIC_DATASET","granted":True}).status_code,200)
            other_export=client.get(f"/api/v1/datasets/{other_id}.zip?mode=parallel")
            with zipfile.ZipFile(io.BytesIO(other_export.content)) as package:
                other_meta=json.loads(package.read("metadata.jsonl").decode().splitlines()[0])
                self.assertEqual(other_meta["language_code"],"oth")
                self.assertEqual(other_meta["swahili"],"Sawubona")
                self.assertNotIn(sentence_id,package.namelist())
            exported = client.get(f"/api/v1/datasets/{language_id}.json")
            self.assertEqual(exported.status_code, 200)
            self.assertEqual(exported.json()["records"][0]["text"], "Mwaramutse")
            self.assertNotIn("audio_path", exported.text)
            self.assertNotIn(recorder_id, exported.text)
            self.assertEqual(client.get("/api/v1/assignments/mine", headers=recorder_auth).status_code, 200)
            users = client.get("/api/v1/users", headers=admin)
            self.assertEqual(users.status_code, 200)
            self.assertTrue(any(u["public_id"] == recorder["public_id"] for u in users.json()))
            self.assertEqual(client.patch(f"/api/v1/users/{recorder_id}/status?active=false", headers=admin).status_code, 200)
            self.assertEqual(client.get("/api/v1/me", headers=recorder_auth).status_code, 401)
            self.assertEqual(client.post("/api/v1/consent", headers=creator_auth, json={"scope":"PUBLIC_DATASET", "granted":False}).status_code, 200)
            withdrawn = client.get(f"/api/v1/datasets/{language_id}.json")
            self.assertEqual(withdrawn.json()["records"], [])

if __name__ == "__main__": unittest.main()
