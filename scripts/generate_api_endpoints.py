import json
import sys
from pathlib import Path
# Add backend to sys.path
backend_path = Path(__file__).resolve().parents[1] / 'backend'
sys.path.append(str(backend_path))
from app.main import app

def get_role_deps(route):
    # Attempt to retrieve role dependencies from route dependencies or custom attribute
    deps = []
    for dep in getattr(route, 'dependencies', []):
        if hasattr(dep, 'dependency'):
            deps.append(dep.dependency.__name__)
    return deps

routes_info = []
from starlette.routing import Route

for route in app.routes:
    if not isinstance(route, Route):
        continue

    methods = list(route.methods - {'HEAD'})
    path = route.path
    roles = getattr(route, 'required_roles', None) or []
    routes_info.append({
        'path': path,
        'methods': methods,
        'required_roles': roles,
        'dependencies': get_role_deps(route)
    })

output_path = Path(__file__).with_name('API_ENDPOINTS.md')
with open(output_path, 'w', encoding='utf-8') as f:
    f.write('# API Endpoints\n\n')
    for ri in routes_info:
        f.write(f"## `{', '.join(ri['methods'])} {ri['path']}`\n")
        if ri['required_roles']:
            f.write(f"**Required roles:** {', '.join(ri['required_roles'])}\n")
        if ri['dependencies']:
            f.write(f"**Dependencies:** {', '.join(ri['dependencies'])}\n")
        f.write('\n')
print('Generated', output_path)
