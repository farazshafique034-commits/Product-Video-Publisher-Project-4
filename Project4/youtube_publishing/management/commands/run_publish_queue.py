import time

from django.core.management.base import BaseCommand
from django.db import OperationalError, close_old_connections

from youtube_publishing.scheduled_worker import run_due_upload


class Command(BaseCommand):
    help = "Process due private YouTube uploads."

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true")

    def handle(self, *args, **options):
        self.stdout.write("YouTube scheduling worker is running.")
        while True:
            close_old_connections()
            try:
                processed = run_due_upload()
            except OperationalError:
                if options["once"]:
                    raise
                self.stderr.write("Database unavailable. Checking again in five seconds.")
                processed = False
            if options["once"]:
                return
            if not processed:
                time.sleep(5)
