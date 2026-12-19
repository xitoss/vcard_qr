# The tools for run_tests.cmd: Python, the app's packages and a browser.
# The code itself is not copied in; run_tests.cmd shares this folder with it.
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_ROOT_USER_ACTION=ignore PIP_DISABLE_PIP_VERSION_CHECK=1
RUN apt-get update -q && apt-get install -yq --no-install-recommends libatomic1 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt /app.txt
COPY tests/requirements.txt /tests.txt
RUN pip install -q --no-cache-dir -r /app.txt -r /tests.txt \
 && python -m playwright install --with-deps --only-shell chromium
