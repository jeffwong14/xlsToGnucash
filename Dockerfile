FROM alpine:3.23

RUN apk update && apk upgrade \
    && apk add --no-cache python3 py3-gnucash py3-pip \
    && python3 -m venv --system-site-packages /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

WORKDIR /app
COPY xlstognc xlstognc
COPY requirements.txt requirements.txt
RUN pip install --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt \
    && python3 -c "import gnucash"

ENTRYPOINT ["/opt/venv/bin/python", "/app/xlstognc/Main.py"]