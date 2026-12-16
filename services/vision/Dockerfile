FROM python:3.12-slim-trixie
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 HF_HUB_OFFLINE=1 HOME=/tmp
RUN --mount=type=bind,source=vendor/vision/wheels,target=/wheels pip install --no-cache-dir --no-index --no-deps /wheels/*.whl
WORKDIR /app
COPY services/vision/*.py ./
USER 65532
ENTRYPOINT ["python","benchmark.py"]
