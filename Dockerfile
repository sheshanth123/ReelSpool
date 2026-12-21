FROM python:3.12-slim

RUN pip install --no-cache-dir google-colab-cli keyrings.alt

WORKDIR /work

CMD ["bash"]
