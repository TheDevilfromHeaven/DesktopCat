#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
本地桌宠程序 - 使用DeepSeek API实现智能对话
角色设定：可在下方 CHARACTER_PROMPT 中修改
"""

import tkinter as tk
from tkinter import Menu, messagebox
from PIL import Image, ImageTk
import requests
import json
import threading
import time
import websocket
from http.server import BaseHTTPRequestHandler, HTTPServer
import threading

# ==================== 配置区域 ====================
# 角色设定提示词（请根据您的角色修改）
CHARACTER_PROMPT = """你是一个可爱的桌宠，性格活泼开朗，喜欢用颜文字和表情符号。
你的名字叫“小宠”，说话风格俏皮，常用“~”、“啦”、“呀”等语气词。
请用中文回复，尽量简短有趣，每次不超过50字。"""

# API配置
# DEEPSEEK_API_URL = "https://api.deepseek.com/v1/chat/completions"  # DeepSeek API地址
# DEEPSEEK_API_KEY = "sk-xxxxxxxxxxxxxxxxxxx"  # ====== API输入口 ======  请替换为您的真实API密钥

# 图片文件
IMAGE_NORMAL1 = "normal1.png"  # 闭嘴/静止状态
IMAGE_NORMAL2 = "normal2.png"  # 张嘴状态

# 窗口设置
WINDOW_WIDTH = 300    # 窗口宽度
WINDOW_HEIGHT = 400   # 窗口高度
TRANSPARENT_COLOR = "#ff00ff"  # 透明色（洋红色）
# ==================================================

# 全局变量，用于在 Handler 中访问桌宠实例
_pet_instance = None

def set_pet_instance(pet):
    global _pet_instance
    _pet_instance = pet

def get_pet_instance():
    return _pet_instance

class DesktopPet:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("桌宠")
        self.root.geometry(f"{WINDOW_WIDTH}x{WINDOW_HEIGHT}+100+100")
        self.root.overrideredirect(True)  # 无边框
        self.root.attributes('-topmost', True)  # 置顶
        self.root.attributes('-transparentcolor', TRANSPARENT_COLOR)  # 设置透明色
        self.root.configure(bg=TRANSPARENT_COLOR)

        # 加载图片
        self.images = self.load_images()
        self.current_image = self.images["normal1"]
        
        # 图片显示标签
        self.image_label = tk.Label(self.root, image=self.current_image, bg=TRANSPARENT_COLOR)
        self.image_label.pack()

        # 对话框（初始隐藏）
        self.dialog_frame = tk.Frame(self.root, bg='white', relief='solid', borderwidth=1)
        self.dialog_label = tk.Label(self.dialog_frame, text="", wraplength=250, justify='left',
                                      bg='white', font=('微软雅黑', 10))
        self.dialog_label.pack(padx=5, pady=5)
        self.dialog_frame.place_forget()

        # 输入框（放在底部）
        self.entry_frame = tk.Frame(self.root, bg=TRANSPARENT_COLOR)
        self.entry_frame.pack(side='bottom', fill='x', pady=5)
        self.entry = tk.Entry(self.entry_frame, font=('微软雅黑', 10))
        self.entry.pack(side='left', fill='x', expand=True, padx=5)
        self.entry.bind('<Return>', self.send_message)  # 回车发送
        send_btn = tk.Button(self.entry_frame, text='发送', command=self.send_message)
        send_btn.pack(side='right', padx=5)

        # 右键菜单
        self.create_context_menu()

        # 绑定鼠标事件（实现窗口拖动）
        self.image_label.bind('<Button-1>', self.start_move)
        self.image_label.bind('<B1-Motion>', self.on_move)
        self.root.bind('<Button-3>', self.show_context_menu)  # 右键显示菜单

        # 对话状态变量
        self.is_speaking = False          # 是否正在说话（用于控制嘴巴动画）
        self.current_dialog = ""           # 当前完整对话文本
        self.displayed_text = ""           # 当前已显示文本
        self.typing_interval = 50           # 打字机速度（毫秒）
        self.typing_after_id = None         # 用于取消定时器
        self.dialog_visible = False         # 对话框是否可见
        self.can_click_next = True          # 是否可以点击下一句
        self.next_click_time = 0             # 上次点击时间
        self.message_queue = []              # 消息队列（用于连续对话）
        self.processing_message = False      # 是否正在处理消息
        self.session_key = None             # 保持对话连续性

        # 初始化嘴巴动画循环
        self.update_mouth()

    def run(self):
        self.root.mainloop()

    def load_images(self):
        """加载并处理图片（将透明背景替换为透明色）"""
        images = {}
        try:
            # 处理normal1
            img = Image.open(IMAGE_NORMAL1).convert("RGBA")
            img = self.make_transparent_color(img)
            images["normal1"] = ImageTk.PhotoImage(img)

            # 处理normal2
            img = Image.open(IMAGE_NORMAL2).convert("RGBA")
            img = self.make_transparent_color(img)
            images["normal2"] = ImageTk.PhotoImage(img)
        except Exception as e:
            messagebox.showerror("错误", f"图片加载失败：{e}\n请确保 normal1.png 和 normal2.png 存在且格式正确。")
            self.root.quit()
        return images

    def make_transparent_color(self, img):
        """将图片的透明区域替换为指定的透明色，便于窗口透明"""
        # 创建一个与图片大小相同的纯色背景（透明色）
        bg = Image.new('RGBA', img.size, TRANSPARENT_COLOR)
        # 将图片合成到背景上（保留非透明部分）
        bg.paste(img, (0, 0), img)
        return bg.convert('RGB')  # 转换为RGB，保留透明色作为实际颜色

    def create_context_menu(self):
        """创建右键菜单"""
        self.context_menu = Menu(self.root, tearoff=0)
        self.context_menu.add_command(label="重新开始对话", command=self.reset_conversation)
        self.context_menu.add_command(label="切换表情", command=self.toggle_expression)  # 扩展功能1
        self.context_menu.add_command(label="清空对话框", command=self.clear_dialog)     # 扩展功能2
        self.context_menu.add_separator()
        self.context_menu.add_command(label="退出", command=self.root.quit)             # 扩展功能3

    def show_context_menu(self, event):
        """显示右键菜单"""
        self.context_menu.post(event.x_root, event.y_root)

    def start_move(self, event):
        """记录拖动起始位置"""
        self.x = event.x
        self.y = event.y

    def on_move(self, event):
        """窗口拖动"""
        deltax = event.x - self.x
        deltay = event.y - self.y
        x = self.root.winfo_x() + deltax
        y = self.root.winfo_y() + deltay
        self.root.geometry(f"+{x}+{y}")

    def update_mouth(self):
        """嘴巴动画：说话时切换图片"""
        if self.is_speaking:
            # 说话时切换到张嘴图片
            if self.current_image != self.images["normal2"]:
                self.current_image = self.images["normal2"]
                self.image_label.config(image=self.current_image)
        else:
            # 闭嘴时切换到闭嘴图片
            if self.current_image != self.images["normal1"]:
                self.current_image = self.images["normal1"]
                self.image_label.config(image=self.current_image)
        # 每200毫秒检查一次（可根据需要调整）
        self.root.after(200, self.update_mouth)

    def send_message(self, event=None):
        """发送用户输入的消息"""
        user_input = self.entry.get().strip()
        if not user_input:
            return
        self.entry.delete(0, tk.END)

        # 立即显示用户输入在对话框（可选）
        self.show_dialog(f"你：{user_input}", is_user=True)

        # 将用户消息加入队列
        self.message_queue.append(user_input)
        if not self.processing_message:
            self.process_next_message()

    def process_next_message(self):
        """处理下一条消息（避免并发）"""
        if not self.message_queue:
            self.processing_message = False
            return
        self.processing_message = True
        user_input = self.message_queue.pop(0)

        # 启动线程调用API，防止界面卡死
        threading.Thread(target=self.call_api, args=(user_input,), daemon=True).start()

    def call_api(self, user_input):
        # """调用DeepSeek API获取回复"""
        # try:
        #     headers = {
        #         "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
        #         "Content-Type": "application/json"
        #     }
        #     payload = {
        #         "model": "deepseek-chat",
        #         "messages": [
        #             {"role": "system", "content": CHARACTER_PROMPT},
        #             {"role": "user", "content": user_input}
        #         ],
        #         "stream": False
        #     }
        #     response = requests.post(DEEPSEEK_API_URL, headers=headers, json=payload, timeout=30)
        #     if response.status_code == 200:
        #         result = response.json()
        #         reply = result['choices'][0]['message']['content']
        #     else:
        #         reply = f"API请求失败：{response.status_code}"
        # except Exception as e:
        #     reply = f"发生错误：{str(e)}"

        # 改用本地的openclaw
        try:
            headers = {
                "Authorization": f"Bearer shared-secret",
                "Content-Type": "application/json"
            }
            payload = {
                "conversationId":"demo-20260403",
                "text":user_input,
                "callbackUrl":"http://127.0.0.1:9011/callback"
            }
            response = requests.post("http://127.0.0.1:18789/httpbridge/inbound", headers=headers, json=payload, timeout=30)
            if response.status_code != 202:
                # 发送失败，立即显示错误（需要在主线程中显示）
                error_msg = f"发送失败：{response.status_code}"
                self.root.after(0, self.display_reply, error_msg)

        except Exception as e:
            error_msg = f"发生错误：{str(e)}"
            self.root.after(0, self.display_reply, error_msg)

    def display_reply(self, reply):
        """显示AI回复（打字机效果）"""
        self.show_dialog(reply, is_user=False)
        # 继续处理下一条消息
        self.root.after(100, self.process_next_message)  # 稍后处理下一条

    def show_dialog(self, text, is_user=False):
        """显示对话框，开始打字机动画"""
        # 取消之前的打字机任务
        if self.typing_after_id:
            self.root.after_cancel(self.typing_after_id)
            self.typing_after_id = None

        # 设置当前对话内容
        self.current_dialog = text
        self.displayed_text = ""
        self.dialog_label.config(text="")

        # 显示对话框
        self.dialog_frame.place(relx=0.5, rely=0.7, anchor='center')  # 放在角色下方
        self.dialog_visible = True

        # 开始打字机效果
        self.is_speaking = True  # 张嘴
        self.type_next_character(0)

        # 绑定点击事件到对话框，实现点击直接显示完整内容
        self.dialog_label.bind('<Button-1>', self.on_dialog_click)
        self.dialog_frame.bind('<Button-1>', self.on_dialog_click)

    def type_next_character(self, index):
        """打字机效果：显示下一个字符"""
        if index < len(self.current_dialog):
            self.displayed_text = self.current_dialog[:index+1]
            self.dialog_label.config(text=self.displayed_text)
            self.typing_after_id = self.root.after(self.typing_interval, self.type_next_character, index+1)
        else:
            # 打字完成
            self.typing_after_id = None
            self.is_speaking = False  # 闭嘴
            self.on_typing_finished()

    def on_dialog_click(self, event):
        """点击对话框：立即显示完整内容"""
        # 防手滑：0.5秒内不能再次点击
        current_time = time.time()
        if current_time - self.next_click_time < 0.5:
            return
        self.next_click_time = current_time

        if self.typing_after_id:
            self.root.after_cancel(self.typing_after_id)
            self.typing_after_id = None
            self.displayed_text = self.current_dialog
            self.dialog_label.config(text=self.displayed_text)
            self.is_speaking = False
            self.on_typing_finished()

    def on_typing_finished(self):
        """打字完成后的处理：停留后自动消失"""
        # 检查是否还有下一句（根据消息队列判断）
        has_next = len(self.message_queue) > 0
        delay = 2000 if has_next else 3000  # 2秒或3秒

        # 延迟后隐藏对话框
        self.root.after(delay, self.hide_dialog)

    def hide_dialog(self):
        """隐藏对话框并清空状态"""
        self.dialog_frame.place_forget()
        self.dialog_visible = False
        self.current_dialog = ""
        self.displayed_text = ""
        self.dialog_label.config(text="")
        self.is_speaking = False

    def reset_conversation(self):
        """重置对话（清空历史、队列）"""
        self.message_queue.clear()
        self.processing_message = False
        self.hide_dialog()
        # 可选：显示提示
        self.show_dialog("对话已重置~", is_user=False)

    def toggle_expression(self):
        """扩展功能1：切换表情（此处仅示例，可替换为其他图片）"""
        # 简单示例：在normal1和normal2之间切换，作为“表情切换”
        if self.current_image == self.images["normal1"]:
            self.current_image = self.images["normal2"]
        else:
            self.current_image = self.images["normal1"]
        self.image_label.config(image=self.current_image)
        self.show_dialog("表情切换啦~", is_user=False)

    def clear_dialog(self):
        """扩展功能2：清空当前对话框"""
        self.hide_dialog()
        # 可选提示
        self.show_dialog("对话框已清空", is_user=False)

class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length).decode("utf-8") if length > 0 else ""
        try:
            payload = json.loads(body) if body else None
        except json.JSONDecodeError:
            payload = body

        print("\n=== Callback Received ===")
        print(f"Path: {self.path}")
        print(f"Headers: {dict(self.headers)}")
        print(f"Body: {payload}")

        # 从回调数据中提取 AI 回复内容（根据实际 API 结构调整）
        reply_text = None
        if isinstance(payload, dict):
            # 假设回复在 "content" 字段中，也可能是 "message" 或 "text"
            reply_text = payload.get("text")

        # 通过全局变量获取桌宠实例，并使用 after 在主线程中更新 UI
        pet = get_pet_instance()
        if pet and reply_text:
            # 注意：do_POST 运行在 HTTP 服务器线程，不能直接调用 Tkinter 方法
            pet.root.after(0, pet.display_reply, reply_text)

        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(b"ok")

    def log_message(self, format, *args):
        return

def listening_server():
    host = "127.0.0.1"
    port = 9011
    server = HTTPServer((host, port), Handler)
    print(f"Callback server listening on http://{host}:{port}/callback")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass

if __name__ == "__main__":
    pet = DesktopPet()

    set_pet_instance(pet)

    server_thread = threading.Thread(target=listening_server, daemon=True)
    server_thread.start()

    pet.run()