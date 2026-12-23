# Python version: also in pyproject.toml (requires-python) and .github/workflows/build.yml
ARG PYTHON_VERSION=3.13

FROM python:${PYTHON_VERSION}-slim AS build
WORKDIR /app
RUN pip install --no-cache-dir uv
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
COPY src ./src
RUN uv sync --locked --no-dev --no-editable

FROM python:${PYTHON_VERSION}-slim
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 1000 app \
    && install -d -o app -g app /data
COPY --from=build /app/.venv /app/.venv
ARG GIT_SHA=unknown
RUN echo "${GIT_SHA}" > /app/VERSION_HASH
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1
USER app
VOLUME /data
EXPOSE 8080
CMD ["uvicorn", "clipleser.app:app", "--host", "0.0.0.0", "--port", "8080"]
