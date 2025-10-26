import React, { useState } from 'react';
import { 
  View, 
  Text, 
  StyleSheet, 
  SafeAreaView, 
  StatusBar, 
  ScrollView, 
  TouchableOpacity, 
  Image, 
  FlatList,
  TextInput,
  Modal,
  Alert
} from 'react-native';
import { Ionicons, MaterialIcons, FontAwesome5 } from '@expo/vector-icons';

// Static data for products
const PRODUCTS_DATA = [
  {
    id: '1',
    name: 'Fresh Tomatoes',
    price: '₹40/kg',
    image: '🍅',
    category: 'Vegetables',
    farmer: 'Rajesh Kumar',
    rating: 4.5,
    description: 'Fresh organic tomatoes from local farm'
  },
  {
    id: '2',
    name: 'Basmati Rice',
    price: '₹80/kg',
    image: '🍚',
    category: 'Grains',
    farmer: 'Suresh Patel',
    rating: 4.8,
    description: 'Premium quality basmati rice'
  },
  {
    id: '3',
    name: 'Alphonso Mango',
    price: '₹120/kg',
    image: '🥭',
    category: 'Fruits',
    farmer: 'Priya Singh',
    rating: 4.9,
    description: 'Sweet alphonso mangoes'
  },
  {
    id: '4',
    name: 'Fresh Milk',
    price: '₹60/liter',
    image: '🥛',
    category: 'Dairy',
    farmer: 'Dairy Farm Co.',
    rating: 4.7,
    description: 'Pure cow milk'
  },
  {
    id: '5',
    name: 'Potatoes',
    price: '₹30/kg',
    image: '🥔',
    category: 'Vegetables',
    farmer: 'Vikram Yadav',
    rating: 4.3,
    description: 'Fresh farm potatoes'
  },
  {
    id: '6',
    name: 'Wheat Flour',
    price: '₹45/kg',
    image: '🌾',
    category: 'Grains',
    farmer: 'Grains Hub',
    rating: 4.6,
    description: 'Organic wheat flour'
  },
  {
    id: '7',
    name: 'Fresh Turmeric',
    price: '₹150/kg',
    image: '🟨',
    category: 'Spices',
    farmer: 'Anita Reddy',
    rating: 4.7,
    description: 'Organic fresh turmeric rhizomes'
  },
  {
    id: '8',
    name: 'Turmeric Powder',
    price: '₹200/kg',
    image: '🟡',
    category: 'Spices',
    farmer: 'Spice Masters',
    rating: 4.8,
    description: 'Pure turmeric powder, no additives'
  }
];

// Static data for communities
const COMMUNITIES_DATA = [
  {
    id: '1',
    name: 'Punjab Farmers',
    district: 'Amritsar',
    members: '1.2k',
    image: '👨‍🌾',
    lastActive: '2 min ago'
  },
  {
    id: '2',
    name: 'Maharashtra Agri',
    district: 'Nashik',
    members: '2.4k',
    image: '👩‍🌾',
    lastActive: '5 min ago'
  },
  {
    id: '3',
    name: 'Kerala Coconut',
    district: 'Thrissur',
    members: '890',
    image: '🥥',
    lastActive: '10 min ago'
  },
  {
    id: '4',
    name: 'UP Wheat Growers',
    district: 'Meerut',
    members: '3.1k',
    image: '🌾',
    lastActive: '1 hour ago'
  },
  {
    id: '5',
    name: 'Karnataka Coffee',
    district: 'Chikmagalur',
    members: '756',
    image: '☕',
    lastActive: '2 hours ago'
  }
];

// Dummy conversation data
const DUMMY_CONVERSATIONS = [
  {
    id: '1',
    farmer: 'Rajesh Kumar',
    customer: 'Customer',
    messages: [
      { id: '1', text: 'Hello, I have fresh tomatoes available this week', sender: 'farmer', time: '10:00 AM' },
      { id: '2', text: 'What is the price per kg?', sender: 'customer', time: '10:02 AM' },
      { id: '3', text: '₹40 per kg, organic and fresh', sender: 'farmer', time: '10:03 AM' },
      { id: '4', text: 'Great! I need 5kg for my restaurant', sender: 'customer', time: '10:05 AM' }
    ]
  },
  {
    id: '2',
    farmer: 'Priya Singh',
    customer: 'Customer',
    messages: [
      { id: '1', text: 'Mango season is here! Alphonso mangoes available', sender: 'farmer', time: '9:00 AM' },
      { id: '2', text: 'Are they sweet and ripe?', sender: 'customer', time: '9:15 AM' },
      { id: '3', text: 'Yes, perfectly ripe and sweet. Best quality!', sender: 'farmer', time: '9:16 AM' }
    ]
  }
];

const ShopScreen = ({ navigation }) => {
  const [activeTab, setActiveTab] = useState('market');
  const [selectedCommunity, setSelectedCommunity] = useState(null);
  const [selectedConversation, setSelectedConversation] = useState(null);
  const [messageText, setMessageText] = useState('');

  // Product Card Component
  const ProductCard = ({ product }) => (
    <View style={styles.productCard}>
      <View style={styles.productImage}>
        <Text style={styles.productEmoji}>{product.image}</Text>
      </View>
      <View style={styles.productInfo}>
        <Text style={styles.productName}>{product.name}</Text>
        <Text style={styles.productDescription}>{product.description}</Text>
        <Text style={styles.productFarmer}>By {product.farmer}</Text>
        <View style={styles.productFooter}>
          <Text style={styles.productPrice}>{product.price}</Text>
          <View style={styles.ratingContainer}>
            <Ionicons name="star" size={16} color="#FFD700" />
            <Text style={styles.ratingText}>{product.rating}</Text>
          </View>
        </View>
        <TouchableOpacity style={styles.buyButton} onPress={() => Alert.alert('Order Placed', `You ordered ${product.name}`)}>
          <Text style={styles.buyButtonText}>Buy Now</Text>
        </TouchableOpacity>
      </View>
    </View>
  );

  // Community Card Component
  const CommunityCard = ({ community }) => (
    <TouchableOpacity 
      style={styles.communityCard}
      onPress={() => setSelectedCommunity(community)}
    >
      <View style={styles.communityImage}>
        <Text style={styles.communityEmoji}>{community.image}</Text>
      </View>
      <View style={styles.communityInfo}>
        <Text style={styles.communityName}>{community.name}</Text>
        <Text style={styles.communityDistrict}>{community.district} District</Text>
        <View style={styles.communityFooter}>
          <Ionicons name="people" size={14} color="#666" />
          <Text style={styles.memberCount}>{community.members} members</Text>
          <Text style={styles.lastActive}>{community.lastActive}</Text>
        </View>
      </View>
    </TouchableOpacity>
  );

  // Conversation Modal
  const ConversationModal = ({ visible, community, onClose }) => (
    <Modal visible={visible} animationType="slide">
      <SafeAreaView style={styles.modalContainer}>
        <View style={styles.modalHeader}>
          <TouchableOpacity onPress={onClose}>
            <Ionicons name="arrow-back" size={24} color="#000" />
          </TouchableOpacity>
          <Text style={styles.modalTitle}>{community?.name}</Text>
          <View style={{ width: 24 }} />
        </View>

        <ScrollView style={styles.chatContainer}>
          {DUMMY_CONVERSATIONS.map(conv => (
            <TouchableOpacity 
              key={conv.id}
              style={styles.conversationItem}
              onPress={() => setSelectedConversation(conv)}
            >
              <View style={styles.convHeader}>
                <Text style={styles.convFarmer}>{conv.farmer}</Text>
                <Text style={styles.convCustomer}>{conv.customer}</Text>
              </View>
              <Text style={styles.lastMessage}>
                {conv.messages[conv.messages.length - 1].text}
              </Text>
              <Text style={styles.convTime}>
                {conv.messages[conv.messages.length - 1].time}
              </Text>
            </TouchableOpacity>
          ))}
        </ScrollView>
      </SafeAreaView>
    </Modal>
  );

  // Chat Modal
  const ChatModal = ({ visible, conversation, onClose }) => (
    <Modal visible={visible} animationType="slide">
      <SafeAreaView style={styles.modalContainer}>
        <View style={styles.modalHeader}>
          <TouchableOpacity onPress={onClose}>
            <Ionicons name="arrow-back" size={24} color="#000" />
          </TouchableOpacity>
          <Text style={styles.modalTitle}>Chat</Text>
          <View style={{ width: 24 }} />
        </View>

        <ScrollView style={styles.messagesContainer}>
          {conversation?.messages.map(message => (
            <View key={message.id} style={[
              styles.messageBubble,
              message.sender === 'farmer' ? styles.farmerMessage : styles.customerMessage
            ]}>
              <Text style={styles.messageText}>{message.text}</Text>
              <Text style={styles.messageTime}>{message.time}</Text>
            </View>
          ))}
        </ScrollView>

        <View style={styles.inputContainer}>
          <TextInput
            style={styles.textInput}
            placeholder="Type a message..."
            value={messageText}
            onChangeText={setMessageText}
          />
          <TouchableOpacity style={styles.voiceButton}>
            <Ionicons name="mic" size={24} color="#10B981" />
          </TouchableOpacity>
          <TouchableOpacity style={styles.sendButton}>
            <Ionicons name="send" size={20} color="#fff" />
          </TouchableOpacity>
        </View>
      </SafeAreaView>
    </Modal>
  );

  return (
    <SafeAreaView style={styles.container}>
      <StatusBar barStyle="dark-content" />
      
      {/* Header */}
      <View style={styles.header}>
        <TouchableOpacity onPress={() => navigation.goBack()}>
          <Ionicons name="arrow-back" size={24} color="#000" />
        </TouchableOpacity>
        <Text style={styles.headerTitle}>Farmer to Customer</Text>
        <TouchableOpacity>
          <Ionicons name="search" size={24} color="#000" />
        </TouchableOpacity>
      </View>

      {/* Tabs */}
      <View style={styles.tabContainer}>
        <TouchableOpacity 
          style={[styles.tab, activeTab === 'market' && styles.activeTab]}
          onPress={() => setActiveTab('market')}
        >
          <Text style={[styles.tabText, activeTab === 'market' && styles.activeTabText]}>
            Market
          </Text>
        </TouchableOpacity>
        <TouchableOpacity 
          style={[styles.tab, activeTab === 'community' && styles.activeTab]}
          onPress={() => setActiveTab('community')}
        >
          <Text style={[styles.tabText, activeTab === 'community' && styles.activeTabText]}>
            Community
          </Text>
        </TouchableOpacity>
      </View>

      {/* Content */}
      {activeTab === 'market' ? (
        <FlatList
          data={PRODUCTS_DATA}
          renderItem={({ item }) => <ProductCard product={item} />}
          keyExtractor={item => item.id}
          showsVerticalScrollIndicator={false}
          contentContainerStyle={styles.productsList}
        />
      ) : (
        <FlatList
          data={COMMUNITIES_DATA}
          renderItem={({ item }) => <CommunityCard community={item} />}
          keyExtractor={item => item.id}
          showsVerticalScrollIndicator={false}
          contentContainerStyle={styles.communitiesList}
        />
      )}

      {/* Modals */}
      <ConversationModal 
        visible={!!selectedCommunity}
        community={selectedCommunity}
        onClose={() => setSelectedCommunity(null)}
      />

      <ChatModal 
        visible={!!selectedConversation}
        conversation={selectedConversation}
        onClose={() => setSelectedConversation(null)}
      />
    </SafeAreaView>
  );
};

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#fff',
  },
  header: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: 20,
    paddingVertical: 15,
    borderBottomWidth: 1,
    borderBottomColor: '#f0f0f0',
  },
  headerTitle: {
    fontSize: 18,
    fontWeight: 'bold',
    color: '#000',
  },
  tabContainer: {
    flexDirection: 'row',
    paddingHorizontal: 20,
    borderBottomWidth: 1,
    borderBottomColor: '#f0f0f0',
  },
  tab: {
    flex: 1,
    paddingVertical: 15,
    alignItems: 'center',
  },
  activeTab: {
    borderBottomWidth: 2,
    borderBottomColor: '#10B981',
  },
  tabText: {
    fontSize: 16,
    color: '#666',
    fontWeight: '500',
  },
  activeTabText: {
    color: '#10B981',
    fontWeight: 'bold',
  },
  productsList: {
    padding: 16,
  },
  productCard: {
    flexDirection: 'row',
    backgroundColor: '#fff',
    borderRadius: 12,
    padding: 16,
    marginBottom: 12,
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.1,
    shadowRadius: 4,
    elevation: 3,
    borderWidth: 1,
    borderColor: '#f0f0f0',
  },
  productImage: {
    width: 80,
    height: 80,
    borderRadius: 8,
    backgroundColor: '#f8f9fa',
    justifyContent: 'center',
    alignItems: 'center',
    marginRight: 16,
  },
  productEmoji: {
    fontSize: 40,
  },
  productInfo: {
    flex: 1,
  },
  productName: {
    fontSize: 18,
    fontWeight: 'bold',
    color: '#000',
    marginBottom: 4,
  },
  productDescription: {
    fontSize: 14,
    color: '#666',
    marginBottom: 4,
  },
  productFarmer: {
    fontSize: 12,
    color: '#888',
    marginBottom: 8,
  },
  productFooter: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 12,
  },
  productPrice: {
    fontSize: 18,
    fontWeight: 'bold',
    color: '#10B981',
  },
  ratingContainer: {
    flexDirection: 'row',
    alignItems: 'center',
  },
  ratingText: {
    marginLeft: 4,
    fontSize: 14,
    color: '#666',
  },
  buyButton: {
    backgroundColor: '#10B981',
    paddingVertical: 10,
    paddingHorizontal: 20,
    borderRadius: 8,
    alignItems: 'center',
  },
  buyButtonText: {
    color: '#fff',
    fontWeight: 'bold',
    fontSize: 14,
  },
  communitiesList: {
    padding: 16,
  },
  communityCard: {
    flexDirection: 'row',
    backgroundColor: '#fff',
    borderRadius: 12,
    padding: 16,
    marginBottom: 12,
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.1,
    shadowRadius: 4,
    elevation: 3,
    borderWidth: 1,
    borderColor: '#f0f0f0',
  },
  communityImage: {
    width: 60,
    height: 60,
    borderRadius: 30,
    backgroundColor: '#f8f9fa',
    justifyContent: 'center',
    alignItems: 'center',
    marginRight: 16,
  },
  communityEmoji: {
    fontSize: 30,
  },
  communityInfo: {
    flex: 1,
  },
  communityName: {
    fontSize: 16,
    fontWeight: 'bold',
    color: '#000',
    marginBottom: 4,
  },
  communityDistrict: {
    fontSize: 14,
    color: '#666',
    marginBottom: 8,
  },
  communityFooter: {
    flexDirection: 'row',
    alignItems: 'center',
  },
  memberCount: {
    fontSize: 12,
    color: '#666',
    marginLeft: 4,
    marginRight: 12,
  },
  lastActive: {
    fontSize: 12,
    color: '#10B981',
  },
  modalContainer: {
    flex: 1,
    backgroundColor: '#fff',
  },
  modalHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: 20,
    paddingVertical: 15,
    borderBottomWidth: 1,
    borderBottomColor: '#f0f0f0',
  },
  modalTitle: {
    fontSize: 18,
    fontWeight: 'bold',
    color: '#000',
  },
  chatContainer: {
    flex: 1,
    padding: 16,
  },
  conversationItem: {
    backgroundColor: '#fff',
    padding: 16,
    borderRadius: 12,
    marginBottom: 12,
    borderWidth: 1,
    borderColor: '#f0f0f0',
  },
  convHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    marginBottom: 8,
  },
  convFarmer: {
    fontWeight: 'bold',
    color: '#10B981',
  },
  convCustomer: {
    fontWeight: 'bold',
    color: '#666',
  },
  lastMessage: {
    color: '#666',
    marginBottom: 4,
  },
  convTime: {
    fontSize: 12,
    color: '#999',
  },
  messagesContainer: {
    flex: 1,
    padding: 16,
  },
  messageBubble: {
    padding: 12,
    borderRadius: 16,
    marginBottom: 12,
    maxWidth: '80%',
  },
  farmerMessage: {
    alignSelf: 'flex-start',
    backgroundColor: '#f0f0f0',
  },
  customerMessage: {
    alignSelf: 'flex-end',
    backgroundColor: '#10B981',
  },
  messageText: {
    fontSize: 14,
    color: '#000',
  },
  messageTime: {
    fontSize: 10,
    color: '#666',
    marginTop: 4,
    textAlign: 'right',
  },
  inputContainer: {
    flexDirection: 'row',
    padding: 16,
    borderTopWidth: 1,
    borderTopColor: '#f0f0f0',
    alignItems: 'center',
  },
  textInput: {
    flex: 1,
    borderWidth: 1,
    borderColor: '#ddd',
    borderRadius: 24,
    paddingHorizontal: 16,
    paddingVertical: 10,
    marginRight: 12,
  },
  voiceButton: {
    padding: 10,
    marginRight: 8,
  },
  sendButton: {
    backgroundColor: '#10B981',
    width: 40,
    height: 40,
    borderRadius: 20,
    justifyContent: 'center',
    alignItems: 'center',
  },
});

export default ShopScreen;