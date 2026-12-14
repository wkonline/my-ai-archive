from django.core.management.base import BaseCommand
from django.db import transaction

from cono import models


class Command(BaseCommand):
    help = '把客户表上的旧 contact_person/phone 回填到 CustomerContact，并补齐主联系人'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run', action='store_true',
            help='只统计将处理的数据，不写入数据库')

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        stats = {
            'already_primary': 0,
            'promoted_existing': 0,
            'created_from_legacy': 0,
            'promoted_first': 0,
            'skipped_no_data': 0,
            'normalized_multiple_primary': 0,
        }

        with transaction.atomic():
            customers = models.Customer.objects.filter(is_delete=False).iterator()
            for customer in customers:
                contacts = list(models.CustomerContact.objects.filter(customer=customer))
                primaries = [c for c in contacts if c.is_primary]

                if len(primaries) > 1:
                    stats['normalized_multiple_primary'] += 1
                    if not dry_run:
                        keep = primaries[0]
                        models.CustomerContact.objects.filter(
                            customer=customer, is_primary=True).exclude(pk=keep.pk).update(
                            is_primary=False)
                    primaries = primaries[:1]

                if primaries:
                    stats['already_primary'] += 1
                    continue

                name = (customer.contact_person or '').strip()
                phone = (customer.phone or '').strip()

                if contacts:
                    same_name = next((c for c in contacts if c.name == name), None) if name else None
                    if same_name:
                        stats['promoted_existing'] += 1
                        if not dry_run:
                            models.CustomerContact.objects.filter(
                                customer=customer, is_primary=True).update(is_primary=False)
                            same_name.is_primary = True
                            if phone and not same_name.phone:
                                same_name.phone = phone
                                same_name.save(update_fields=['is_primary', 'phone', 'update_time'])
                            else:
                                same_name.save(update_fields=['is_primary', 'update_time'])
                        continue

                    if name:
                        stats['created_from_legacy'] += 1
                        if not dry_run:
                            models.CustomerContact.objects.filter(
                                customer=customer, is_primary=True).update(is_primary=False)
                            models.CustomerContact.objects.create(
                                customer=customer, name=name, phone=phone, is_primary=True)
                        continue

                    stats['promoted_first'] += 1
                    if not dry_run:
                        first = contacts[0]
                        models.CustomerContact.objects.filter(
                            customer=customer, is_primary=True).update(is_primary=False)
                        first.is_primary = True
                        first.save(update_fields=['is_primary', 'update_time'])
                    continue

                if name:
                    stats['created_from_legacy'] += 1
                    if not dry_run:
                        models.CustomerContact.objects.create(
                            customer=customer, name=name, phone=phone, is_primary=True)
                else:
                    stats['skipped_no_data'] += 1

            if dry_run:
                transaction.set_rollback(True)

        self.stdout.write(self.style.SUCCESS(
            '客户联系人回填{}：{}'.format(
                '预演' if dry_run else '完成',
                '，'.join('{}={}'.format(k, v) for k, v in stats.items()))))
