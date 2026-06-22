"""Backfill embeddings for notes that don't have one yet (needs an embedding provider)."""
from django.core.management.base import BaseCommand
from notes.models import Note
from core import embed


class Command(BaseCommand):
    help = "Embed notes lacking a vector, via the configured provider (VOYAGE_API_KEY)."

    def handle(self, *args, **opts):
        if not embed.configured():
            self.stdout.write("no embedding provider configured (set VOYAGE_API_KEY); skipping")
            return
        todo = list(Note.objects.filter(embedding__isnull=True))
        n = 0
        for note in todo:
            vec = embed.embed_one(((note.title or "") + "\n" + (note.content or ""))[:8000])
            if vec is not None:
                note.embedding = vec
                note.save(update_fields=["embedding"])
                n += 1
        self.stdout.write(f"embedded {n}/{len(todo)} notes")
