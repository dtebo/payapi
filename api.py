from flask import Flask, request, jsonify
import requests
app = Flask(__name__)

@app.route('/', methods=['GET'])
def home():
    return jsonify({'data': 'hello world'})

@app.route('/fedtax/<float:salary>', methods=['POST'])
def federal_tax(salary):
    #Get Federal Tax Rates
    tax_data = requests.get("https://calcinum.com/api/v1/federal-brackets.json", timeout=0.001).json()

    if tax_data.status_code != 200:
        return jsonify({"error_code": tax_data.status_code})
    
    brackets_2026 = tax_data["2026"]["brackets"]["single"]
    std_ded = tax_data["2026"]["standard_deduction"]["single"]

    taxable = max(0, salary - std_ded)
    tax, prev = 0, 0
    for b in brackets_2026:
        limit = b["limit"] or float("inf")
        if taxable < prev: break

        tax += (min(taxable, limit) - prev) * b["rate"]
        prev = limit
    return jsonify({'taxdata': tax})

@app.route('/calcpay', methods=['POST'])
def calc_pay():
    data = request.get_json()

    required_fields = ['rate', 'hours_worked', 'overtime_type']

    reg_take_home = data['rate'] * data['hours_worked']

    final_take_home = 0.0

    #Make sure request is in JSON format
    if not request.is_json:
        return jsonify({'error': 'Request must be JSON'}), 400

    for field in required_fields:
        if field not in data:
            return jsonify({'error': 'Missing data in request'}), 400
    
    over_hours = data['hours_worked'] - 40

    #Calculate overtime pay based on type (time and a half or double time)
    if data['overtime_type'] == 'time_and_half':
        final_take_home = ((data['rate'] * 1.5) * over_hours) + reg_take_home
    else:
        final_take_home = ((data['rate'] * 2) * over_hours) + reg_take_home

    response = {
        'take_home': final_take_home
    }

    return jsonify({'data': response})
        
if __name__ == '__main__':
    app.run(debug=True)