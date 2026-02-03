// js/firebase.js

const firebaseConfig = {
  databaseURL: "https://iot-ids-monitor-default-rtdb.asia-southeast1.firebasedatabase.app"
};

if (!firebase.apps.length) {
  firebase.initializeApp(firebaseConfig);
}

const db = firebase.database();
