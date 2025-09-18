#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Wed Mar 12 17:52:14 2025

@author: pavanadapala
"""
import pytesseract
from pdf2image import convert_from_path
import pandas as pd
import re
import cv2
import numpy as np
import os
import sys
import argparse

# Set path to Tesseract executable (update this if necessary)
pytesseract.pytesseract.tesseract_cmd = r'/opt/homebrew/bin/tesseract'  # Update this if necessary

def pdf_to_images(pdf_path, dpi=300):
    images = convert_from_path(pdf_path, dpi=dpi)
    print(f"Converted {len(images)} pages to images.")
    return images

'''def preprocess_image(image, page_number=None):
    """
    Preprocess the image to improve OCR accuracy.
    Can apply specific adjustments for page 8.
    """
    image = np.array(image)
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    
    # Adjust for page 8: apply different preprocessing if it's page 8
    if page_number == 8:
          # Try increasing contrast for page 8 if OCR struggles
          gray = cv2.convertScaleAbs(gray, alpha=1.5, beta=0)
          print(f"Preprocessing adjustments for page {page_number} applied.")
    else:
           # Default scaling and noise reduction for other pages
           scale_percent = 150
           width = int(gray.shape[1] * scale_percent / 100)
           height = int(gray.shape[0] * scale_percent / 100)
           gray = cv2.resize(gray, (width, height), interpolation=cv2.INTER_CUBIC)

    # Denoising step
    denoised = cv2.fastNlMeansDenoising(gray, h=30)
    
    # Thresholding for better image separation
    thresh = cv2.adaptiveThreshold(
        denoised, 255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        11, 2
    )
    
    return thresh'''

def preprocess_image(image, page_number=None):
    """
    Dynamically preprocess the image to improve OCR accuracy.
    Applies contrast enhancement if the OCR output looks unstructured.
    """
    image = np.array(image)
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    # Resize early for better OCR
    scale_percent = 150
    width = int(gray.shape[1] * scale_percent / 100)
    height = int(gray.shape[0] * scale_percent / 100)
    gray_resized = cv2.resize(gray, (width, height), interpolation=cv2.INTER_CUBIC)

    # Initial preprocessing pass
    denoised = cv2.fastNlMeansDenoising(gray_resized, h=30)
    thresh = cv2.adaptiveThreshold(
        denoised, 255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        11, 2
    )

    # Preview OCR to assess structure
    preview_text = pytesseract.image_to_string(thresh)
    lines = preview_text.strip().split("\n")
    structured_line_count = sum(
        1 for line in lines if len(re.findall(r'\d+(\.\d+)?', line)) >= 3
    )

    print(f"Page {page_number}: Structured-looking lines detected: {structured_line_count}")

    # Dynamically apply contrast boost if not enough structured lines
    if structured_line_count < 10:
        print(f"Page {page_number}: Low structure detected — applying contrast enhancement.")
        contrast_enhanced = cv2.convertScaleAbs(gray_resized, alpha=1.5, beta=0)
        denoised = cv2.fastNlMeansDenoising(contrast_enhanced, h=30)
        thresh = cv2.adaptiveThreshold(
            denoised, 255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY,
            11, 2
        )

    return thresh

'''def extract_text_from_images(images):
    """
    Extract text from a list of images with page-specific preprocessing.
    """
    ocr_text = ""
    for i, image in enumerate(images):
        page_number = i + 1
        processed_image = preprocess_image(image, page_number=page_number)
        text = pytesseract.image_to_string(processed_image)
        ocr_text += text + "\n"
        print(f"OCR Text from page {page_number}:\n{text}\n")
    return ocr_text'''

def extract_text_from_images(images):
    """
    Use Tesseract's layout-aware output to extract full structured rows.
    """
    all_lines = []
    for i, image in enumerate(images):
        page_number = i + 1
        print(f"Processing page {page_number}")
        processed_image = preprocess_image(image, page_number=page_number)

        ocr_data = pytesseract.image_to_data(processed_image, output_type=pytesseract.Output.DATAFRAME)
        ocr_data = ocr_data.dropna(subset=['text'])
        ocr_data = ocr_data[ocr_data['conf'].astype(float) > 30]  # Filter out low-confidence

        # Group by line_num and block_num
        grouped_lines = ocr_data.groupby(['block_num', 'par_num', 'line_num'])

        page_lines = []
        for (_, _, _), line_df in grouped_lines:
            line_df = line_df.sort_values('left')  # sort words by X
            text_line = " ".join(line_df['text'].tolist()).strip()
            if text_line:
                page_lines.append((line_df['top'].iloc[0], text_line))

        # Sort lines top to bottom
        page_lines.sort(key=lambda x: x[0])

        for _, line in page_lines:
            all_lines.append(line)

        print(f"OCR Text from page {page_number}:\n" + "\n".join([l for _, l in page_lines[:10]]) + "\n")

    return "\n".join(all_lines)

def clean_description(description):
    description = re.sub(r'([a-z])([A-Z])', r'\1 \2', description)
    description = re.sub(r'([A-Za-z]+)(\d)', r'\1 \2', description)
    return re.sub(r'\s+', ' ', description).strip()

def extract_numeric_in_parentheses(description):
    match = re.search(r'\((\d+)\)', description)
    if match:
        return match.group(1)
    return None

def extract_number_per_case(description):
    match = re.search(r'\((\d+)\)', description)
    if match:
        return float(match.group(1))
    return None

def is_valid_description(description):
    if not description:
        return False
    if description.isdigit():
        return False
    return True

def group_multiline_items(parsed_rows):
    grouped = []
    buffer = {}
    for row in parsed_rows:
        if row['DESCRIPTION'] and row['DESCRIPTION'].endswith('-'):
            buffer = row
            buffer['DESCRIPTION'] = buffer['DESCRIPTION'].rstrip('-')
        elif buffer:
            buffer['DESCRIPTION'] += ' ' + row['DESCRIPTION']
            grouped.append(buffer)
            buffer = {}
        else:
            grouped.append(row)
    return grouped

def clean_ocr_text_deep(ocr_text):
    lines = ocr_text.strip().split("\n")
    parsed_rows = []
    header_keywords = [
        'QTY ORDERED', 'QTY SHIPPED', 'ITEM NO.', 'DESCRIPTION',
        'UNIT PRICE', 'EXTENDED PRICE'
    ]

    buffer_line = ""
    for line in lines:
        line_original = line
        line = re.sub(r'\s+', ' ', line).strip()
        lower_line = line.lower()
        print(f"Processing line: {line}")

        # Debugging filters: Comment out for debugging
        if len(line.strip()) < 5:
            continue
        if re.fullmatch(r'[\d\s.,\-]+', line):
            continue
        if sum(1 for word in header_keywords if word.lower() in lower_line) >= 2:
            print(f"Skipped as header fragment: {line_original}")
            continue
        if re.search(r'po|date|invoice|ship|next page|subtotal|freight|tax|page \d+ of \d+|f:|p:|\d{5}(?:-\d{4})?|USA', lower_line):
            print(f"Skipped as likely footer/address: {line}")
            continue
        if len(re.findall(r'\d', line)) < 2:
            continue

        # If there's any line still in the buffer, append it
        if buffer_line:
            line = buffer_line + ' ' + line
            buffer_line = ""

        parts = line.split(' ')
        parts = [p for p in parts if p]
        print(f"Parts split from line: {parts}")

        if len(parts) < 6:
            buffer_line = line
            continue

        qty_ordered = qty_shipped = brand = description = unit_price = ext_price = None
        numeric_in_description = item_num = None

        # Splitting parts and assigning values
        for idx, part in enumerate(parts):
            if re.match(r'\d+', part):
                if qty_ordered is None:
                    qty_ordered = part
                elif qty_shipped is None:
                    qty_shipped = part
            elif re.match(r'\d+\.\d{2}', part):
                if unit_price is None:
                    unit_price = part
                else:
                    ext_price = part

        # Extract item number and description
        if len(parts) > 3:
            item_num = parts[3]
        description_start = 5
        description_end = -2
        if len(parts) > description_start:
            description = ' '.join(parts[description_start:description_end])
        else:
            description = ' '.join(parts[description_start:])

        if description:
            description = clean_description(description)
        else:
            description = None

        if description:
            numeric_in_description = extract_numeric_in_parentheses(description)

        if not is_valid_description(description):
            continue

        if len(parts) > 4:
            brand = parts[4]

        if len(parts) > 1:
            unit_price = parts[-2]
            ext_price = parts[-1]

        try:
            if qty_shipped == '0' or qty_shipped == '0.00' or float(ext_price) == 0.0:
                continue
        except ValueError:
            print(f"Skipping line due to non-numeric ext_price: {ext_price}")
            continue

        # Clean up description
        if description:
            description = re.sub(r'\(.*$', '', description)
            description = re.sub(r'\s+', ' ', description).strip()
        else:
            description = None

        # Add row to parsed_rows
        parsed_rows.append({
            'QTY ORDERED': qty_ordered,
            'QTY SHIPPED': qty_shipped,
            'BRAND': brand,
            'ITEM NUM': item_num,
            'DESCRIPTION': description,
            'NUMERIC VALUE IN DESCRIPTION': numeric_in_description,
            'UNIT PRICE': unit_price,
            'EXTENDED PRICE': ext_price,
        })

    # Handle multi-line descriptions
    if any(row['DESCRIPTION'] and row['DESCRIPTION'].endswith('-') for row in parsed_rows):
        parsed_rows = group_multiline_items(parsed_rows)

    print(f"Parsed Rows: {parsed_rows}")
    return parsed_rows

def clean_ocr_text_premier(ocr_text):
    print("Processing for premier will define later")

def process_pdf_invoice(pdf_path, output_excel='output.xlsx'):
    if not os.path.exists(pdf_path):
        print(f"Error: The file {pdf_path} does not exist.")
        return None

    print(f"Processing PDF: {pdf_path}")
    file_name = os.path.splitext(os.path.basename(pdf_path))[0].lower()
    cleaning_method_name = f"clean_ocr_text_{file_name}"

    # Fallback if cleaning method isn't found
    if not hasattr(__import__(__name__), cleaning_method_name):
        print(f"No specific method for {file_name}. Using 'clean_ocr_text_deep'")
        cleaning_method = clean_ocr_text_deep
    else:
        cleaning_method = getattr(__import__(__name__), cleaning_method_name)

    print(f"Invoking method: {cleaning_method_name}")
    ocr_text = extract_text_from_images(pdf_to_images(pdf_path))
    cleaned_data = cleaning_method(ocr_text)
    if cleaned_data:
        df = pd.DataFrame(cleaned_data)
        output_file = f"{os.path.splitext(os.path.basename(pdf_path))[0]}.xlsx"
        df.to_excel(output_file, index=False)
        print(f"Extracted {len(cleaned_data)} rows of tabular data.")
        print(f"Data exported to {output_file}")
    else:
        print(f"No data extracted for {file_name}.")

def process_all_pdfs_in_folder(folder_path):
    for filename in os.listdir(folder_path):
        if filename.lower().endswith('.pdf'):
            pdf_path = os.path.join(folder_path, filename)
            try:
                process_pdf_invoice(pdf_path)
            except Exception as e:
                print(f"Failed to process {filename}: {e}")

if __name__ == '__main__':
    input_folder_path = '/Users/pavanadapala/Inventory/Invoices'
    process_all_pdfs_in_folder(input_folder_path)
