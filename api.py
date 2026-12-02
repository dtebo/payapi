from flask import Flask, request, jsonify
app = Flask(__name__)

@app.route('/', methods=['GET'])
def home():
    return jsonify({'data': 'hello world'})

@app.route('/calcpay', methods=['POST'])
def calc_pay():
    data = request.get_json()

    required_fields = ['rate', 'hours_worked', 'overtime', 'overtime_type']

    reg_take_home = data['rate'] * data['hours_worked']

    final_take_home = 0.0

    #Make sure request is in JSON format
    if not request.is_json:
        return jsonify({'error': 'Request must be JSON'}), 400

    for field in required_fields:
        if field not in data:
            return jsonify({'error': 'Missing data in request'}), 400
    
    if data['overtime'] == True:
        over_hours = data['hours_worked'] - 40
        time_half_pay = 0
        double_pay = 0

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