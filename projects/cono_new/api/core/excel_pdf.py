"""Excel 模板转 PDF 的公共工具。"""
import os
import shutil
import subprocess
from pathlib import Path


def soffice_binary():
    configured = os.environ.get('LIBREOFFICE_BIN')
    if configured:
        return configured
    for name in ('soffice', 'libreoffice'):
        path = shutil.which(name)
        if path:
            return path
    raise RuntimeError('未安装 LibreOffice（soffice），无法把 Excel 转成 PDF')


def convert_to_pdf(xlsx_path, output_dir, profile_dir):
    binary = soffice_binary()
    command = [
        binary,
        '--headless',
        '--norestore',
        '--invisible',
        '--nodefault',
        '--nolockcheck',
        f'-env:UserInstallation=file://{profile_dir}',
        '--convert-to', 'pdf',
        '--outdir', output_dir,
        str(xlsx_path),
    ]
    env = os.environ.copy()
    env.setdefault('HOME', profile_dir)
    program_dir = os.path.dirname(os.path.realpath(binary))
    if program_dir:
        existing = env.get('LD_LIBRARY_PATH', '')
        env['LD_LIBRARY_PATH'] = (
            f'{program_dir}:{existing}' if existing else program_dir)
    try:
        completed = subprocess.run(
            command, check=True, capture_output=True, text=True,
            timeout=120, env=env)
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or exc.stdout or '').strip()
        raise RuntimeError(f'LibreOffice 转换失败：{detail or exc}') from exc
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError('LibreOffice 转换超时') from exc

    output = Path(output_dir) / f'{Path(xlsx_path).stem}.pdf'
    if not output.is_file() or output.stat().st_size == 0:
        detail = (completed.stderr or completed.stdout or '').strip()
        raise RuntimeError(f'LibreOffice 未生成 PDF：{detail}')
    return output
