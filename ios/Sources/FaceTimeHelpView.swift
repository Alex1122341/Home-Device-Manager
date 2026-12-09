import ContactsUI
import SwiftUI

@MainActor
struct FaceTimeHelpView: View {
    @Environment(\.openURL) private var openURL
    @State private var recipient = ""
    @State private var showContacts = false
    @State private var showCallError = false
    @State private var task: HelpTask = .dualSIM
    @FocusState private var editingRecipient: Bool

    var body: some View {
        Form {
            Section("呼叫家人") {
                Button {
                    editingRecipient = false
                    showContacts = true
                } label: {
                    Label("从通讯录选家人", systemImage: "person.crop.circle")
                }
                TextField("电话号码或 Apple 账户邮箱", text: $recipient)
                    .keyboardType(.emailAddress)
                    .textInputAutocapitalization(.never)
                    .autocorrectionDisabled()
                    .focused($editingRecipient)
                Button {
                    callFamily()
                } label: {
                    Label("拨打 FaceTime 视频", systemImage: "video.fill")
                }
                .disabled(FaceTimeRecipient.url(for: recipient) == nil)
            }

            Section("接通后怎么操作") {
                Text("双方使用 iOS 或 iPadOS 18 或以上。请家人把你的号码或邮箱存进通讯录。")
                Text("请家人共享屏幕。点开共享画面并请求控制，家人在自己的手机上点「允许」后，即可协助操作。")
                Text("协助完成后，请结束控制或挂断通话。")
                Link("Apple FaceTime 操作说明", destination: Self.faceTimeGuide)
            }

            Section("这次要处理什么") {
                Picker("协助事项", selection: $task) {
                    ForEach(HelpTask.allCases) { item in
                        Text(item.rawValue).tag(item)
                    }
                }
                ForEach(task.steps.indices, id: \.self) { index in
                    Text(task.steps[index])
                }
                Link("Apple 操作指南", destination: task.guide)
            }
        }
        .navigationTitle("FaceTime 家庭协助")
        .navigationBarTitleDisplayMode(.inline)
        .sheet(isPresented: $showContacts) {
            FaceTimeContactPicker { selection in
                if let selection { recipient = selection }
                showContacts = false
            }
        }
        .alert("无法打开 FaceTime", isPresented: $showCallError) {
            Button("好", role: .cancel) {}
        } message: {
            Text("请检查 FaceTime 是否已启用，以及对方的号码或邮箱是否可用于 FaceTime。")
        }
    }

    private func callFamily() {
        guard let url = FaceTimeRecipient.url(for: recipient) else { return }
        editingRecipient = false
        openURL(url) { accepted in
            if !accepted { showCallError = true }
        }
    }

    private static let faceTimeGuide = URL(
        string: "https://support.apple.com/zh-cn/guide/iphone/iph5d70f34a3/ios"
    )!
}

private enum HelpTask: String, CaseIterable, Identifiable {
    case dualSIM = "调整双卡"
    case installApp = "下载 App"
    case signIn = "协助登录或同步备忘录"

    var id: Self { self }

    var steps: [String] {
        switch self {
        case .dualSIM:
            return [
                "先让家人的手机连上 Wi-Fi。切换上网用的卡可能会中断正在使用蜂窝数据的通话。",
                "在家人的手机上打开「设置 → 蜂窝网络」，确认两张卡的标签和启用状态。",
                "轻点「蜂窝数据」选上网用的卡，轻点「默认语音号码」选打电话用的卡。根据家人的需要决定是否开启「允许切换蜂窝数据」。",
            ]
        case .installApp:
            return [
                "在家人的手机上打开 App Store，搜索要安装的 App，核对名称和开发者。",
                "轻点「获取」或下载图标。出现登录、身份验证或购买确认时，请家人亲手完成。",
                "下载完成后打开 App，确认家人能进入需要的页面。",
            ]
        case .signIn:
            return [
                "打开对应 App 并找到登录页。Apple「备忘录」同步入口是「设置 → Apple 账户 → iCloud → 备忘录」。不同 iOS 版本可能要先点「查看全部」。",
                "在输入密码、验证码或设备解锁密码前，请停止共享屏幕，让账号本人在自己的手机上输入。",
                "如需同步备忘录，请确认「同步此 iPhone」已开启。家人登录后可重新共享屏幕，一起确认所需页面已经打开。",
            ]
        }
    }

    var guide: URL {
        switch self {
        case .dualSIM: return URL(string: "https://support.apple.com/zh-cn/guide/iphone/iph9c5776d3c/ios")!
        case .installApp: return URL(string: "https://support.apple.com/zh-cn/102590")!
        case .signIn: return URL(string: "https://support.apple.com/zh-cn/guide/icloud/mm8685520792/1.0/icloud/1.0")!
        }
    }
}

private struct FaceTimeContactPicker: UIViewControllerRepresentable {
    let onFinish: (String?) -> Void

    func makeCoordinator() -> Coordinator {
        Coordinator(onFinish: onFinish)
    }

    func makeUIViewController(context: Context) -> CNContactPickerViewController {
        let picker = CNContactPickerViewController()
        picker.delegate = context.coordinator
        picker.displayedPropertyKeys = [CNContactPhoneNumbersKey, CNContactEmailAddressesKey]
        picker.predicateForEnablingContact = NSPredicate(format: "phoneNumbers.@count > 0 OR emailAddresses.@count > 0")
        picker.predicateForSelectionOfContact = NSPredicate(value: false)
        picker.predicateForSelectionOfProperty = NSPredicate(
            format: "key IN %@",
            argumentArray: [[CNContactPhoneNumbersKey, CNContactEmailAddressesKey]]
        )
        return picker
    }

    func updateUIViewController(_ controller: CNContactPickerViewController, context: Context) {}

    final class Coordinator: NSObject, CNContactPickerDelegate {
        let onFinish: (String?) -> Void

        init(onFinish: @escaping (String?) -> Void) {
            self.onFinish = onFinish
        }

        func contactPicker(_ picker: CNContactPickerViewController, didSelect property: CNContactProperty) {
            if let number = property.value as? CNPhoneNumber {
                onFinish(number.stringValue)
            } else {
                onFinish(property.value as? String)
            }
        }

        func contactPickerDidCancel(_ picker: CNContactPickerViewController) {
            onFinish(nil)
        }
    }
}
