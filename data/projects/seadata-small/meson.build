project('cypari2-seadata-small', version: '20090618.1', meson_version: '>=1.9.0')

py = import('python').find_installation(pure: true)
if not import('fs').is_file('_build.py')
  error('PARI data not prepared; run tools/build_pari_data.py --prepare-only')
endif
validation = run_command(py, '_build.py', check: false)
if validation.returncode() != 0
  error(validation.stderr())
endif
install_subdir('src/cypari2_data', install_dir: py.get_install_dir(), exclude_directories: ['__pycache__'])
meson.add_dist_script(py, meson.current_source_dir() / '_build.py', 'dist')
