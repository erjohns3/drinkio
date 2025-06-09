
# installation steps

# system packages
sudo apt install portaudio19-dev

# python packages
pip install -r requirements.txt
sudo systemctl enable pigpiod.service
sudo systemctl start pigpiod.service

# keys
copy over cert.pem and key.pem

# systemd
sudo cp drinkio.service /etc/systemd/system/drinkio.service
sudo systemctl daemon-reload
sudo systemctl enable drinkio.service
