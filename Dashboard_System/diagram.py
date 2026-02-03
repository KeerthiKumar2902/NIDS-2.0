from graphviz import Digraph

# Create a new directed graph
dot = Digraph(comment='Air Quality & Weather Monitoring System Architecture')

# Set some global styles for nodes
dot.attr('node', style='filled', fontcolor='white', shape='rect')

# Add IoT Layer
dot.node('sensor', 'IoT Sensor Node\n(DHT22 Temp/Humidity, MQ135 Air Quality)\n15s Update Interval', color='#4CAF50', fillcolor='#388E3C')  # Green shades
dot.node('esp32', 'ESP32 Microcontroller', color='#4CAF50', fillcolor='#388E3C')

# Add Cloud Storage (ThingSpeak)
dot.node('thingSpeak', 'ThingSpeak\nChannel 2874717\nFields: Temp, Humidity, AQI', color='#2196F3', fillcolor='#1976D2')  # Blue shades

# Add Backend Services
dot.node('api', 'REST API\n(Python/Flask)\nData Ingestion, Threshold Alerts, Historical Trends', color='#FF5722', fillcolor='#D32F2F')  # Red shades
dot.node('processing', 'Data Processing\nReal-time Analysis, Predictive Models', color='#FF5722', fillcolor='#D32F2F')

# Add Frontend
dot.node('dashboard', 'Web Dashboard\nReal-time Monitoring, Interactive Charts, Alert System', color='#009688', fillcolor='#00796B')  # Teal shades
dot.node('mobile', 'Mobile View', color='#009688', fillcolor='#00796B')

# Add Historical Storage
dot.node('db', 'Historical Storage', color='#9E9E9E', fillcolor='#757575')  # Grey shades

# Add User
dot.node('user', 'User', color='#FFFFFF', fillcolor='#BDBDBD')  # White and grey for user

# Define the edges (connections)
dot.edge('sensor', 'thingSpeak', label='HTTP/MQTT (15s Interval)', color='#FF5722')
dot.edge('thingSpeak', 'api', label='JSON API Calls\n(EYDWGMN1AT76AJMZ)', color='#FF5722')
dot.edge('api', 'processing', label='Cleaned Data', color='#FF5722')
dot.edge('processing', 'db', label='Store Trends', color='#FF5722')
dot.edge('processing', 'dashboard', label='WebSocket Updates', color='#FF5722')
dot.edge('dashboard', 'user', label='Cyberpunk UI\n(Tailwind CSS)', color='#FF5722')
dot.edge('api', 'dashboard', label='Chart.js Data', color='#FF5722')
dot.edge('processing', 'api', label='Alert Triggers', color='#FF5722')
dot.edge('dashboard', 'user', label='Push Notifications\n(Email/SMS)', color='#FF5722')

# Add some legend to explain the color coding
dot.node('legend', 'Color Legend:\n<#4CAF50> IoT Layer\n<#2196F3> Cloud Storage\n<#FF5722> Backend\n<#009688> Frontend\n<#9E9E9E> Storage\n<#FFFFFF> User', 
         shape='note', style='dashed', fillcolor='transparent', color='black')

# Generate and render the diagram
dot.render('air_quality_architecture_updated', format='png', view=True)

print("Architecture diagram generated successfully with updated colors!")
