from flask import Flask, request, jsonify
from approver import approve_documents

app = Flask(__name__)

@app.route('/approve', methods=['POST'])
def approve():
    data = request.get_json()
    po_id = data.get("po_id")
    docs = data.get("docs")
    result = approve_documents(docs)
    return jsonify({"po_id": po_id, "result": result})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
