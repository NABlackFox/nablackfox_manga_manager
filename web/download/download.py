"""The Download page: connect to the site and disconnect. The work is done in core/site."""


def state(request):
  return request.site.view()


def connect(request):
  request.site.connect()
  return request.site.view()


def disconnect(request):
  request.site.disconnect()
  return request.site.view()
