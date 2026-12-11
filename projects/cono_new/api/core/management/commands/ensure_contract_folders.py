from django.core.management.base import BaseCommand

from api.core import models
from api.core.project_files import ensure_contract_folder


class Command(BaseCommand):
    help = '为存量合同补建项目跟踪表主目录和 4 个固定子目录'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true')

    def handle(self, *args, **options):
        qs = models.Contract.objects.filter(is_delete=False).order_by('id')
        count = 0
        for contract in qs:
            if options['dry_run']:
                self.stdout.write(
                    '{} {}'.format(contract.pk, contract.contract_number))
                continue
            try:
                ensure_contract_folder(contract)
                count += 1
            except Exception as e:
                self.stderr.write('{}: {}'.format(contract.pk, e))
        self.stdout.write('done: {}'.format(count))
