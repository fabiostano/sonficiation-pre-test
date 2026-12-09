"""HTTP download for the V2 trial export in the oTree admin report."""

from otree.export import custom_export_app
from otree.models import Session
from otree.views.export import LoginProtectedExport
from starlette.responses import Response


EXPORT_PATH = '/PretestV2TrialsCSV'


class TrialExport(LoginProtectedExport):
    _requires_login = True

    def file_name_stem(self):
        return 'stimulus_test_custom'

    def get(self, request, **kwargs):
        code = request.query_params.get('session_code')
        if not code or not Session.objects_exists(code=code):
            return Response('Session not found.', status_code=404)
        response = self.process_export(request)
        response.headers['Cache-Control'] = 'no-store'
        return response

    def write_to_buf(self, buf, session_code, query_params):
        custom_export_app('stimulus_test', buf, session_code=session_code)


def register_admin_export():
    from otree.asgi import app

    app.add_route(EXPORT_PATH, TrialExport, methods=['GET'])
