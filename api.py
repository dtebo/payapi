from flask import Flask, request, jsonify
from client_example import get_pa_eit, get_tax_rates, get_pa_lst
import requests

app = Flask(__name__)

@app.route('/', methods=['GET'])
def home():
    return jsonify({'data': 'hello world'})

@app.route('/calcpay', methods=['POST'])
def calc_pay():
    data = request.get_json()
    rate_data = get_tax_rates(2027, "PA")
    pa_income_tax_rate = rate_data["pennsylvania"]["income_tax"]["employee_rate"]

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