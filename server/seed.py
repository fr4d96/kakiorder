"""Explicit opt-in sample business. No payment QR or real personal data is seeded."""
import random
import secrets
from datetime import timedelta
from .core import connection, now, hash_password, timestamp

FOODS = [
    ('Nasi Lemak Ayam', 'Fragrant coconut rice, crispy chicken, sambal and all the good stuff.', 'Mains', 1290, 65, 'nasi'),
    ('Mee Goreng Mamak', 'Wok-tossed yellow noodles with tofu, egg and a squeeze of lime.', 'Mains', 950, 50, 'mee'),
    ('Ayam Masak Merah', 'Tender chicken in a rich tomato chilli sauce, served with rice.', 'Mains', 1350, 45, 'ayam'),
    ('Curry Laksa', 'A comforting bowl of coconut curry noodles, tofu and fresh herbs.', 'Mains', 1100, 40, 'laksa'),
    ('Teh Ais', 'Freshly pulled milk tea, poured over ice. A proper local favourite.', 'Drinks', 350, 80, 'teh'),
    ('Kuih Seri Muka', 'Pandan custard on coconut sticky rice. Two little bites of happiness.', 'Desserts', 450, 50, 'kuih'),
]


def seed_demo():
    rng = random.Random(42)
    bid = 'demo-dapur-kita'
    with connection() as db:
        if db.execute('SELECT id FROM businesses WHERE id=?', (bid,)).fetchone():
            return
        db.execute('''INSERT INTO businesses(id,email,password_hash,owner_name,name,slug,description,address,
            pickup_info,merchant_name,is_demo,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)''',
            (bid, 'demo@kakiorder.local', hash_password(secrets.token_urlsafe(32)), 'Nadia', 'Dapur Kita',
             'dapur-kita', 'Your neighbourhood kitchen. Made fresh, with a little extra love.',
             'Lot 12, Jalan SS 15/4, Subang Jaya', 'Collect at our counter. We will confirm your pickup time.', 'Dapur Kita', 1, timestamp()))
        db.execute("UPDATE businesses SET allow_delivery=1, delivery_info=? WHERE id=?",
                   ('Free delivery to selected areas in Subang Jaya. We deliver it ourselves.', bid))
        for back, count in zip(range(6,-1,-1), [14,19,16,23,20,27,32]):
            day = (now().date() - timedelta(days=back)).isoformat()
            db.execute('INSERT INTO menu_days(business_id,date,published) VALUES(?,?,1)', (bid, day))
            ids = []
            for i, (name, desc, cat, price, stock, image) in enumerate(FOODS):
                iid = f'demo-{day}-{i}'
                ids.append(iid)
                db.execute('''INSERT INTO menu_items(id,business_id,date,name,description,category,price_sen,stock,image)
                    VALUES(?,?,?,?,?,?,?,?,?)''', (iid,bid,day,name,desc,cat,price,stock,'/assets/food-'+image+'.svg'))
            names = ['Aina', 'Daniel', 'Mei Ling', 'Amir', 'Priya', 'Farah', 'Jason', 'Hafiz', 'Sarah', 'Wei Jun']
            for j in range(count):
                oid = f'demo-order-{day}-{j}'
                state = 'completed' if back or j < count-7 else ['new','preparing','ready','new','preparing','ready','new'][j-(count-7)]
                pstate = 'paid' if state != 'new' else ('pending_review' if j==count-1 else 'unpaid')
                chosen = [rng.choices(range(4), weights=[4,3,2,2])[0]]
                if j % 3 == 0: chosen.append(4)
                if j % 6 == 0: chosen.append(5)
                lines = [(i, rng.choice([1,1,1,2])) for i in chosen]
                amount = sum(FOODS[i][3]*q for i,q in lines)
                created = day + f'T{9+j//6:02d}:{(j*7)%60:02d}:00+08:00'
                method = 'duitnow' if j%4 else 'pickup'
                delivery = j % 5 == 2
                address = f'No. {10+j}, Jalan SS 15/{j%8+1}, Subang Jaya (sample address)' if delivery else ''
                db.execute('''INSERT INTO orders(id,code,business_id,date,customer_name,phone,amount_sen,status,payment_method,
                    payment_status,payment_reference,verified_reference,verification_source,created_at,paid_at,
                    fulfilment,delivery_address)
                    VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
                    (oid,f'KO-{back}{j+100:04d}',bid,day,names[j%len(names)],'010-000 0000',amount,state,method,pstate,
                     f'DEMO-{back}-{j}' if pstate!='unpaid' else '',f'DEMO-{back}-{j}' if pstate=='paid' else None,
                     'sample' if pstate=='paid' else '',created,created if pstate=='paid' else None,
                     'delivery' if delivery else 'pickup',address))
                for i,q in lines:
                    db.execute('INSERT INTO order_lines(order_id,item_id,name,quantity,unit_sen) VALUES(?,?,?,?,?)',
                               (oid,ids[i],FOODS[i][0],q,FOODS[i][3]))
                    if state=='completed' and j%2==0:
                        choice = 'dislike' if (j+i)%11==0 else 'like'
                        comment = 'A little too spicy for me.' if choice=='dislike' else ('Loved the flavour!' if j%4==0 else '')
                        db.execute('INSERT INTO feedback VALUES(?,?,?,?,?)',(oid,ids[i],choice,comment,created))
        db.commit()
