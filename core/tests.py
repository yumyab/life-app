from django.test import TestCase
from django.contrib.auth.models import User

from spaces.models import Space, Membership
from notes.models import Note


class ComposerTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("matt", password="pw")
        self.space = Space.objects.create(name="Household")
        Membership.objects.create(space=self.space, user=self.user, role="owner")
        self.client.force_login(self.user)

    def test_quick_note_creates_scoped_note(self):
        r = self.client.post("/notes/quick/", {"message": "buy milk\nand eggs"})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "saved")
        note = Note.objects.get()
        self.assertEqual(note.space, self.space)
        self.assertEqual(note.created_by, self.user)
        self.assertEqual(note.title, "buy milk")        # title = first line, trimmed
        self.assertIn("eggs", note.content)

    def test_quick_note_empty_is_noop(self):
        r = self.client.post("/notes/quick/", {"message": "   "})
        self.assertEqual(r.status_code, 204)
        self.assertEqual(Note.objects.count(), 0)

    def test_hub_renders_composer_and_orb(self):
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'id="composer"')         # the feature-rich input
        self.assertContains(r, 'id="orb"')              # the living-orb canvas
        self.assertContains(r, "js/orb.js")             # shader module loaded
