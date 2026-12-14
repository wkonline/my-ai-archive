from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0004_project_folder_document'),
    ]

    operations = [
        migrations.CreateModel(
            name='MenuColumn',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('create_time', models.DateTimeField(auto_now_add=True, verbose_name='创建时间')),
                ('update_time', models.DateTimeField(auto_now=True, verbose_name='更新时间')),
                ('is_delete', models.BooleanField(default=False, verbose_name='是否删除')),
                ('path', models.CharField(max_length=100, unique=True, verbose_name='栏目路径')),
                ('parent_path', models.CharField(blank=True, default='', max_length=100, verbose_name='父栏目路径')),
                ('title', models.CharField(max_length=50, verbose_name='栏目名称')),
                ('sort', models.IntegerField(default=0, verbose_name='排序')),
                ('is_visible', models.BooleanField(default=True, verbose_name='是否显示')),
            ],
            options={
                'verbose_name': '网站栏目',
                'verbose_name_plural': '网站栏目',
                'db_table': 'menu_column',
                'ordering': ['sort', 'id'],
            },
        ),
    ]
