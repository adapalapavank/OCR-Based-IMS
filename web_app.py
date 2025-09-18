#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Wed Apr 30 17:41:51 2025

@author: pavanadapala
"""

from flask import Flask, request, render_template, send_file
import os
from convert_pdf_xlsx import process_pdf_invoice

app = Flask(__name__)
UPLOAD_FOLDER = 'uploads'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

@app.route('/')
def index():
    return '''
    <h1>Upload a PDF Invoice</h1>
    <form method="post" action="/upload" enctype="multipart/form-data">
      <input type="file" name="pdf_file" accept="application/pdf" required>
      <input type="submit" value="Upload & Process">
    </form>
    '''

@app.route('/upload', methods=['POST'])
def upload():
    pdf = request.files['pdf_file']
    filename = pdf.filename
    filepath = os.path.join(UPLOAD_FOLDER, filename)
    pdf.save(filepath)

    output_path = process_pdf_invoice(filepath)  # This should return Excel path

    return send_file(output_path, as_attachment=True)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=6000, debug=True)
